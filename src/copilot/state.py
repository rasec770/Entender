"""Estado vivo de la reunion mantenido por el copiloto.

El estado se serializa a JSON para enviarlo al LLM y para persistirlo en disco.
Los campos estan disenados para llenar las 5 tarjetas del panel UI.
"""
from dataclasses import dataclass, field, asdict
from typing import List, Optional
import json
import time


@dataclass
class Question:
    text: str
    asked_by: Optional[str] = None
    timestamp: float = field(default_factory=time.time)
    answered: bool = False


@dataclass
class Doubt:
    text: str
    quote: Optional[str] = None
    timestamp: float = field(default_factory=time.time)


@dataclass
class Decision:
    text: str
    kind: str = "decision"
    owner: Optional[str] = None
    timestamp: float = field(default_factory=time.time)


@dataclass
class MeetingState:
    tema_actual: str = ""
    historial_temas: List[str] = field(default_factory=list)
    preguntas_planteadas: List[Question] = field(default_factory=list)
    dudas: List[Doubt] = field(default_factory=list)
    preguntas_sugeridas: List[str] = field(default_factory=list)
    decisiones: List[Decision] = field(default_factory=list)
    resumen_corto: str = ""
    last_update: float = field(default_factory=time.time)
    total_analyses: int = 0

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=indent)

    def to_compact_dict(self) -> dict:
        return {
            "tema_actual": self.tema_actual,
            "historial_temas": self.historial_temas[-5:],
            "preguntas_planteadas": [
                {"text": q.text, "answered": q.answered}
                for q in self.preguntas_planteadas[-15:]
            ],
            "dudas": [{"text": d.text, "quote": d.quote} for d in self.dudas[-10:]],
            "preguntas_sugeridas": self.preguntas_sugeridas[-10:],
            "decisiones": [
                {"text": d.text, "kind": d.kind, "owner": d.owner}
                for d in self.decisiones
            ],
            "resumen_corto": self.resumen_corto,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MeetingState":
        state = cls()
        state.tema_actual = data.get("tema_actual", "")
        state.historial_temas = list(data.get("historial_temas", []))
        state.resumen_corto = data.get("resumen_corto", "")
        for q in data.get("preguntas_planteadas", []):
            state.preguntas_planteadas.append(
                Question(
                    text=q.get("text", ""),
                    asked_by=q.get("asked_by"),
                    answered=q.get("answered", False),
                )
            )
        for d in data.get("dudas", []):
            state.dudas.append(Doubt(text=d.get("text", ""), quote=d.get("quote")))
        state.preguntas_sugeridas = list(data.get("preguntas_sugeridas", []))
        for d in data.get("decisiones", []):
            state.decisiones.append(
                Decision(
                    text=d.get("text", ""),
                    kind=d.get("kind", "decision"),
                    owner=d.get("owner"),
                )
            )
        return state

    def merge_update(self, update: dict) -> None:
        """Aplica un delta devuelto por el LLM al estado actual."""
        new_tema = update.get("tema_actual", "").strip()
        if new_tema and new_tema != self.tema_actual:
            if self.tema_actual:
                self.historial_temas.append(self.tema_actual)
            self.tema_actual = new_tema

        for q in update.get("nuevas_preguntas", []):
            text = (q.get("text") or "").strip()
            if not text:
                continue
            if any(text == ex.text for ex in self.preguntas_planteadas):
                continue
            self.preguntas_planteadas.append(
                Question(text=text, asked_by=q.get("asked_by"))
            )

        for resolved_text in update.get("preguntas_respondidas", []):
            for q in self.preguntas_planteadas:
                if q.text == resolved_text:
                    q.answered = True

        for d in update.get("nuevas_dudas", []):
            text = (d.get("text") or "").strip()
            if not text:
                continue
            if any(text == ex.text for ex in self.dudas):
                continue
            self.dudas.append(Doubt(text=text, quote=d.get("quote")))

        sugerencias = update.get("preguntas_sugeridas", [])
        if isinstance(sugerencias, list):
            self.preguntas_sugeridas = [s for s in sugerencias if isinstance(s, str) and s.strip()]

        for d in update.get("nuevas_decisiones", []):
            text = (d.get("text") or "").strip()
            if not text:
                continue
            if any(text == ex.text for ex in self.decisiones):
                continue
            self.decisiones.append(
                Decision(text=text, kind=d.get("kind", "decision"), owner=d.get("owner"))
            )

        resumen = update.get("resumen_corto", "").strip()
        if resumen:
            self.resumen_corto = resumen

        self.last_update = time.time()
        self.total_analyses += 1
