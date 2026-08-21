"""Analizador incremental con Claude (Anthropic) y prompt caching.

Cada llamada envia el estado anterior + texto nuevo y espera un JSON con
el delta a aplicar. El system prompt se cachea para reducir costo.
"""
import json
import os
import re
from typing import Optional

from anthropic import Anthropic

from ..config import settings
from .state import MeetingState
from .logbus import log
from .cost_tracker import CostTracker
from .image_helper import encode_image_for_claude


COPILOT_MODEL_LIVE = "claude-haiku-4-5"
COPILOT_MODEL_FINAL = "claude-sonnet-4-6"


SYSTEM_PROMPT = """Eres el "Copiloto" de una reunion en vivo. Tu trabajo es ayudar al usuario
a ENTENDER lo que se discute mientras la reunion sucede.

A partir de la transcripcion (que llega en bloques nuevos cada ~25 segundos)
mantendras un estado estructurado con:

  - tema_actual: el subtema concreto que se discute AHORA (no el tema general).
    Cambialo cuando los participantes claramente cambian de foco.
  - nuevas_preguntas: preguntas explicitamente formuladas por participantes en
    el bloque nuevo. Incluye texto literal o cercano. Si puedes inferir quien
    pregunto, ponlo en asked_by.
  - preguntas_respondidas: textos exactos de preguntas previas (de
    estado_anterior.preguntas_planteadas) que ya quedaron contestadas en este
    bloque. Solo cita las que de verdad fueron respondidas.
  - nuevas_dudas: puntos de confusion, ambiguedad, contradiccion o falta de
    claridad detectados en el bloque. Cada una con una cita literal corta
    como evidencia.
  - preguntas_sugeridas: hasta 5 preguntas QUE EL USUARIO PODRIA HACER para
    aclarar el tema actual o resolver las dudas. Reemplazan completamente las
    sugerencias anteriores. Deben ser concretas y accionables, no genericas.
  - nuevas_decisiones: acuerdos tomados o action items asignados en el bloque.
    Usa kind="decision" para acuerdos y kind="action" para tareas concretas.
    Incluye owner si se nombra a alguien.
  - resumen_corto: 1-2 frases que describan donde va la reunion ahora mismo.
    Reescribelo cada vez para que refleje el estado actual.

HABLANTES:
La transcripcion viene diarizada en dos niveles. Cada linea empieza con
una etiqueta entre corchetes:
  - [Yo]       -> el USUARIO (microfono local). Siempre es la misma
                 persona y se llama "Yo".
  - [Otros]    -> participante remoto sin diarizar (audio del sistema /
                 Meet / Zoom, segmento muy corto para identificarlo).
  - [Otros:A], [Otros:B], [Otros:C] ... -> participantes remotos
                 diarizados. La letra es estable dentro de la reunion:
                 [Otros:A] siempre es la misma persona, [Otros:B] otra
                 distinta, etc. (Hasta ~6 voces.)

Usa estas etiquetas en "asked_by" y "owner" cuando puedas, ej:
  - "asked_by": "Yo"
  - "asked_by": "Otros:A"
  - "owner": "Otros:B"

Si en el bloque queda claro un nombre propio asociado a una etiqueta
(ej. "[Otros:B] hola, soy Juan"), a partir de ahi preferi el nombre real
("asked_by": "Juan") en lugar de "Otros:B". Cuando solo veas "Otros"
suelto (sin letra) significa que el modelo no pudo identificar a quien
de los remotos pertenece ese turno; usalo igual pero con menos confianza
de atribucion.

CONTEXTO VISUAL:
Si recibes una o mas imagenes junto al texto, son capturas de pantalla o
fotos que los participantes estan VIENDO en este momento (pizarra, codigo,
slides, documentos). Usalas como contexto para entender el subtema actual,
nombres propios, formulas, diagramas. Pueden contener informacion que NO
esta en la transcripcion. Si la imagen aclara una duda detectada antes,
puedes marcarla como respondida.

REGLAS CRITICAS:
1. Responde EXCLUSIVAMENTE con JSON valido, sin texto antes ni despues, sin
   markdown ni bloques de codigo. Solo el objeto JSON.
2. Todo en espanol, sin importar el idioma de la reunion.
3. Si un campo no tiene novedad, devuelvelo vacio ([] o "") - NO repitas
   informacion del estado anterior.
4. No inventes preguntas, dudas o decisiones que no aparezcan en el bloque
   nuevo. Es preferible un campo vacio a alucinar contenido.
5. Las preguntas_sugeridas SI son creativas tuyas, basadas en el contexto.

Schema exacto de tu respuesta:
{
  "tema_actual": "string",
  "nuevas_preguntas": [{"text": "string", "asked_by": "string|null"}],
  "preguntas_respondidas": ["string"],
  "nuevas_dudas": [{"text": "string", "quote": "string|null"}],
  "preguntas_sugeridas": ["string"],
  "nuevas_decisiones": [{"text": "string", "kind": "decision|action", "owner": "string|null"}],
  "resumen_corto": "string"
}"""


class CopilotAnalyzer:
    def __init__(self, api_key: Optional[str] = None, model: str = COPILOT_MODEL_LIVE,
                 cost_tracker: Optional[CostTracker] = None):
        self.api_key = api_key or settings.ANTHROPIC_API_KEY
        if not self.api_key:
            raise RuntimeError(
                "Falta ANTHROPIC_API_KEY. Agregala a tu .env para usar el Copiloto."
            )
        self.client = Anthropic(api_key=self.api_key)
        self.model = model
        self.cost_tracker = cost_tracker

    def analyze_block(
        self,
        state: MeetingState,
        new_text: str,
        images: Optional[list] = None,
        max_tokens: int = 1024,
    ) -> dict:
        """Envia (estado, bloque nuevo, imagenes opcionales) y devuelve el delta."""
        if not new_text.strip() and not images:
            return {}

        previous_state_json = json.dumps(
            state.to_compact_dict(), ensure_ascii=False, indent=2
        )

        user_text = (
            f"ESTADO_ANTERIOR:\n```json\n{previous_state_json}\n```\n\n"
            f"BLOQUE_NUEVO_DE_TRANSCRIPCION:\n```\n{new_text.strip() or '(sin texto nuevo)'}\n```\n\n"
            "Devuelve SOLO el objeto JSON con los deltas, segun el schema."
        )

        content_blocks: list = []
        if images:
            for img_path in images:
                block = encode_image_for_claude(img_path)
                if block:
                    content_blocks.append(block)
                    log(f"[Copilot] Imagen incluida en analisis: {os.path.basename(img_path)}")
        content_blocks.append({"type": "text", "text": user_text})

        response = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": content_blocks}],
        )

        if self.cost_tracker:
            u = response.usage
            self.cost_tracker.add_haiku_usage(
                input_tokens=getattr(u, "input_tokens", 0) or 0,
                output_tokens=getattr(u, "output_tokens", 0) or 0,
                cache_creation_input_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
                cache_read_input_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
            )

        text = "".join(
            block.text for block in response.content if getattr(block, "type", "") == "text"
        )
        return self._parse_json(text)

    def final_summary(
        self, state: MeetingState, full_transcript: str, max_tokens: int = 4096
    ) -> str:
        """Genera un resumen final pulido en Markdown usando Sonnet."""
        prompt = (
            "Eres un asistente que escribe el ACTA FINAL de una reunion. "
            "Tienes el estado vivo capturado por el copiloto y la transcripcion completa.\n\n"
            f"ESTADO_FINAL:\n```json\n{state.to_json()}\n```\n\n"
            f"TRANSCRIPCION_COMPLETA:\n```\n{full_transcript[-12000:]}\n```\n\n"
            "Escribe un acta en Markdown con secciones:\n"
            "- ## Tema general\n"
            "- ## Subtemas tratados (en orden cronologico)\n"
            "- ## Decisiones tomadas\n"
            "- ## Action items (con responsable si se menciona)\n"
            "- ## Preguntas que quedaron abiertas\n"
            "- ## Dudas o puntos a clarificar\n"
            "- ## Sugerencias del copiloto para una proxima sesion\n\n"
            "Responde SOLO con el Markdown del acta, sin envoltorios."
        )

        response = self.client.messages.create(
            model=COPILOT_MODEL_FINAL,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        if self.cost_tracker:
            u = response.usage
            self.cost_tracker.add_sonnet_usage(
                input_tokens=getattr(u, "input_tokens", 0) or 0,
                output_tokens=getattr(u, "output_tokens", 0) or 0,
            )
        return "".join(
            block.text for block in response.content if getattr(block, "type", "") == "text"
        )

    @staticmethod
    def _parse_json(text: str) -> dict:
        text = text.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```\s*$", "", text)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(0))
                except json.JSONDecodeError:
                    pass
            log(f"[Copilot] No se pudo parsear JSON: {text[:200]}...")
            return {}
