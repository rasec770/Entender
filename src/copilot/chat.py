"""Chat conversacional con el Copiloto.

A diferencia del analizador incremental (que devuelve JSON estructurado), el
chat conversa en lenguaje natural y puede modificar el MeetingState mediante
herramientas (tool use de Anthropic).
"""
import time
from typing import Optional

from anthropic import Anthropic

from ..config import settings
from .state import MeetingState, Question, Doubt, Decision
from .logbus import log
from .cost_tracker import CostTracker
from .image_helper import encode_image_for_claude


CHAT_MODEL = "claude-sonnet-4-6"
MAX_HISTORY_TURNS = 30  # User+assistant pairs to keep in context
MAX_TOOL_ITERATIONS = 5  # Safety limit


CHAT_SYSTEM_PROMPT = """Eres el "Copiloto" de una reunion en vivo. El usuario te
habla en paralelo al analisis automatico para pedirte aclaraciones, sugerencias
y modificaciones del estado.

Tienes acceso a:
- El estado actual de la reunion (tema, preguntas, dudas, decisiones, sugerencias)
- La transcripcion completa de lo que se ha dicho hasta ahora
- Imagenes recientes (si las hay)

Puedes hacer dos cosas:
1. CONVERSAR en lenguaje natural respondiendo lo que el usuario te pregunta.
   Cita texto literal de la transcripcion cuando sea util ("Juan dijo:
   'tenemos hasta el 30 de mayo'").
2. MODIFICAR el estado mediante las herramientas disponibles cuando el usuario
   te lo pida explicitamente ("marca esa pregunta como respondida", "agrega
   esta duda", "cambia el tema actual").

REGLAS:
- Responde SIEMPRE en espanol, sea cual sea el idioma de la reunion.
- Se conciso. El usuario lee tu respuesta rapido en medio de una reunion.
- Cuando uses herramientas, hazlo SOLO si el usuario lo pidio claramente. No
  modifiques el estado por iniciativa propia.
- Despues de usar una herramienta, da una breve confirmacion al usuario."""


TOOLS = [
    {
        "name": "actualizar_tema",
        "description": "Cambia el tema_actual de la reunion. El tema anterior pasa al historial.",
        "input_schema": {
            "type": "object",
            "properties": {
                "nuevo_tema": {"type": "string", "description": "Subtema que se discute ahora."}
            },
            "required": ["nuevo_tema"],
        },
    },
    {
        "name": "agregar_pregunta_planteada",
        "description": "Agrega una pregunta que se hizo en la reunion (texto literal o cercano).",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "asked_by": {"type": "string", "description": "Quien la hizo, opcional."},
            },
            "required": ["text"],
        },
    },
    {
        "name": "marcar_pregunta_respondida",
        "description": "Marca como respondida una pregunta existente. Debe matchear su texto literal.",
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "agregar_duda",
        "description": "Agrega una duda o ambiguedad detectada con su cita literal.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "quote": {"type": "string", "description": "Cita literal corta, opcional."},
            },
            "required": ["text"],
        },
    },
    {
        "name": "reemplazar_sugerencias",
        "description": "Reemplaza la lista de preguntas_sugeridas (max 5).",
        "input_schema": {
            "type": "object",
            "properties": {
                "preguntas": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Lista de preguntas para reemplazar las actuales.",
                }
            },
            "required": ["preguntas"],
        },
    },
    {
        "name": "agregar_decision",
        "description": "Agrega una decision o action item.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "kind": {"type": "string", "enum": ["decision", "action"]},
                "owner": {"type": "string", "description": "Responsable, opcional."},
            },
            "required": ["text"],
        },
    },
]


def _apply_tool(state: MeetingState, name: str, args: dict) -> str:
    """Ejecuta una tool mutando el state. Devuelve mensaje de confirmacion."""
    if name == "actualizar_tema":
        state.merge_update({"tema_actual": args.get("nuevo_tema", "").strip()})
        return f"OK: tema actualizado a '{state.tema_actual}'."
    if name == "agregar_pregunta_planteada":
        state.merge_update({"nuevas_preguntas": [{"text": args["text"], "asked_by": args.get("asked_by")}]})
        return f"OK: pregunta agregada."
    if name == "marcar_pregunta_respondida":
        state.merge_update({"preguntas_respondidas": [args["text"]]})
        return f"OK: pregunta marcada como respondida."
    if name == "agregar_duda":
        state.merge_update({"nuevas_dudas": [{"text": args["text"], "quote": args.get("quote")}]})
        return f"OK: duda agregada."
    if name == "reemplazar_sugerencias":
        state.merge_update({"preguntas_sugeridas": args.get("preguntas", [])})
        return f"OK: {len(args.get('preguntas', []))} sugerencias reemplazadas."
    if name == "agregar_decision":
        state.merge_update({"nuevas_decisiones": [{
            "text": args["text"],
            "kind": args.get("kind", "decision"),
            "owner": args.get("owner"),
        }]})
        return f"OK: {args.get('kind', 'decision')} agregada."
    return f"ERROR: tool desconocida '{name}'."


class CopilotChat:
    def __init__(self, api_key: Optional[str] = None, cost_tracker: Optional[CostTracker] = None):
        self.api_key = api_key or settings.ANTHROPIC_API_KEY
        if not self.api_key:
            raise RuntimeError("Falta ANTHROPIC_API_KEY para el chat.")
        self.client = Anthropic(api_key=self.api_key)
        self.cost_tracker = cost_tracker
        self.history: list[dict] = []  # [{"role": "user"|"assistant", "content": ...}]

    def reset(self):
        self.history = []

    def _context_block(self, state: MeetingState, full_transcript: str) -> str:
        # Truncar transcripcion a los ultimos ~15k caracteres para no inflar
        snippet = full_transcript[-15000:] if full_transcript else "(sin transcripcion aun)"
        return (
            "ESTADO_ACTUAL:\n```json\n"
            + state.to_json(indent=2)
            + "\n```\n\nTRANSCRIPCION_RECIENTE:\n```\n"
            + snippet
            + "\n```"
        )

    def send(self, user_message: str, state: MeetingState, full_transcript: str,
             recent_images: Optional[list] = None) -> str:
        """Envia un mensaje del usuario, ejecuta loop de tools si aplica, devuelve texto."""
        # Construir el primer turno del usuario con contexto adjunto
        content_blocks: list = []
        if recent_images:
            for img_path in recent_images[-2:]:  # max 2 imagenes recientes
                block = encode_image_for_claude(img_path)
                if block:
                    content_blocks.append(block)
        content_blocks.append({
            "type": "text",
            "text": self._context_block(state, full_transcript)
                    + f"\n\nMENSAJE_DEL_USUARIO:\n{user_message}",
        })

        # Agregar al historial el turno del usuario (sin el contexto adjunto, solo el texto crudo)
        messages = self._trim_history() + [{"role": "user", "content": content_blocks}]

        final_text = ""
        for _ in range(MAX_TOOL_ITERATIONS):
            response = self.client.messages.create(
                model=CHAT_MODEL,
                max_tokens=2048,
                system=CHAT_SYSTEM_PROMPT,
                tools=TOOLS,
                messages=messages,
            )

            if self.cost_tracker:
                u = response.usage
                self.cost_tracker.add_sonnet_usage(
                    input_tokens=getattr(u, "input_tokens", 0) or 0,
                    output_tokens=getattr(u, "output_tokens", 0) or 0,
                )

            # Recolectar texto y tool uses
            tool_uses = []
            text_parts = []
            for block in response.content:
                btype = getattr(block, "type", "")
                if btype == "text":
                    text_parts.append(block.text)
                elif btype == "tool_use":
                    tool_uses.append(block)

            current_text = "".join(text_parts).strip()
            if current_text:
                final_text = current_text

            if response.stop_reason != "tool_use" or not tool_uses:
                break

            # Append assistant turn with tool_use, then tool_results
            messages.append({"role": "assistant", "content": response.content})
            tool_results = []
            for tu in tool_uses:
                result = _apply_tool(state, tu.name, tu.input)
                log(f"[Chat] tool {tu.name}({tu.input}) -> {result}")
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tu.id,
                    "content": result,
                })
            messages.append({"role": "user", "content": tool_results})

        # Persistir en historial el turno completo (entrada+salida)
        self.history.append({"role": "user", "content": user_message, "ts": time.time()})
        self.history.append({"role": "assistant", "content": final_text or "(sin respuesta)", "ts": time.time()})
        return final_text or "(sin respuesta)"

    def _trim_history(self) -> list[dict]:
        """Devuelve solo los ultimos MAX_HISTORY_TURNS turnos como mensajes simples."""
        trimmed = self.history[-MAX_HISTORY_TURNS * 2:]
        return [{"role": h["role"], "content": h["content"]} for h in trimmed]

    def dump_markdown(self) -> str:
        """Renderiza el chat como markdown para guardar en disco."""
        lines = ["# Chat con el Copiloto", ""]
        for turn in self.history:
            ts = time.strftime("%H:%M:%S", time.localtime(turn.get("ts", time.time())))
            who = "Tú" if turn["role"] == "user" else "Copiloto"
            lines.append(f"**{ts} · {who}**: {turn['content']}")
            lines.append("")
        return "\n".join(lines)
