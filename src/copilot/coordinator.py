"""Orquestador del copiloto en vivo.

Mantiene el buffer de texto que llega del streaming, dispara analisis cada
~25s o tras una pausa de silencio, y notifica a la UI con el estado actualizado.
"""
import threading
import time
from typing import Callable, Optional

from .analyzer import CopilotAnalyzer
from .state import MeetingState
from .streaming_transcriber import StreamingTranscriber
from .logbus import log


class CopilotCoordinator:
    MAX_IMAGES_PER_ANALYSIS = 3

    def __init__(
        self,
        analyzer: Optional[CopilotAnalyzer] = None,
        on_state_update: Optional[Callable[[MeetingState], None]] = None,
        on_status: Optional[Callable[[str], None]] = None,
        on_partial_text: Optional[Callable[[str], None]] = None,
        on_pending_images: Optional[Callable[[int], None]] = None,
        analysis_interval_s: float = 25.0,
        silence_trigger_s: float = 4.0,
        min_chars_to_analyze: int = 80,
    ):
        self.analyzer = analyzer
        self.on_state_update = on_state_update
        self.on_status = on_status
        self.on_partial_text = on_partial_text
        self.on_pending_images = on_pending_images
        self.analysis_interval_s = analysis_interval_s
        self.silence_trigger_s = silence_trigger_s
        self.min_chars_to_analyze = min_chars_to_analyze

        self.state = MeetingState()
        self.full_transcript: list[str] = []

        self._pending_text: list[str] = []
        self._pending_images: list[str] = []
        self._lock = threading.Lock()
        self._last_finalized_at = time.time()
        self._last_analysis_at = time.time()
        self._stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._analyzing = False

        self._transcribers: list[StreamingTranscriber] = []

    def attach_transcriber(self, transcriber: StreamingTranscriber):
        """Conecta los callbacks de un StreamingTranscriber externo.

        Se puede llamar varias veces para agregar pistas paralelas (ej.
        una para mic y otra para sistema). Todas reportan al mismo estado
        consolidado, prefijando el texto con `transcriber.label`.
        """
        self._transcribers.append(transcriber)
        transcriber.on_partial = self._handle_partial
        transcriber.on_final = self._handle_final

    def _handle_partial(self, text: str, speaker: str = "?"):
        if self.on_partial_text:
            self.on_partial_text(text)

    def _handle_final(self, text: str, speaker: str = "?"):
        clean = text.strip()
        if not clean:
            return
        labeled = f"[{speaker}] {clean}"
        with self._lock:
            self._pending_text.append(labeled)
            self.full_transcript.append(labeled)
            self._last_finalized_at = time.time()

    def add_image(self, path: str):
        """Encolea una imagen para incluirla en el proximo analisis."""
        with self._lock:
            self._pending_images.append(path)
            pending = len(self._pending_images)
        log(f"[Copilot] Imagen encolada para proximo analisis: {path}")
        if self.on_pending_images:
            try:
                self.on_pending_images(pending)
            except Exception:
                pass

    def start(self):
        if self._worker and self._worker.is_alive():
            return
        self._stop_event.clear()
        self._worker = threading.Thread(target=self._loop, daemon=True)
        self._worker.start()
        self._notify_status("listo")

    def stop(self, run_final_analysis: bool = True):
        self._stop_event.set()
        if self._worker:
            self._worker.join(timeout=3.0)
            self._worker = None
        if run_final_analysis:
            self._flush_and_analyze(force=True)

    def _loop(self):
        while not self._stop_event.is_set():
            time.sleep(0.5)
            with self._lock:
                pending_chars = sum(len(t) for t in self._pending_text)
                pending_images = len(self._pending_images)
                idle = time.time() - self._last_finalized_at
                since_last = time.time() - self._last_analysis_at

            has_text_to_analyze = pending_chars >= self.min_chars_to_analyze
            has_images = pending_images > 0

            if not has_text_to_analyze and not has_images:
                continue

            should_analyze = (
                since_last >= self.analysis_interval_s
                or (has_text_to_analyze and idle >= self.silence_trigger_s)
                or (has_images and since_last >= self.analysis_interval_s)
            )
            if should_analyze and not self._analyzing:
                self._flush_and_analyze()

    def _flush_and_analyze(self, force: bool = False):
        with self._lock:
            if not self._pending_text and not self._pending_images and not force:
                return
            block = "\n".join(self._pending_text).strip()
            # Tomar las ultimas N imagenes para no inflar costo
            images = self._pending_images[-self.MAX_IMAGES_PER_ANALYSIS:]
            self._pending_text = []
            self._pending_images = []
            self._last_analysis_at = time.time()

        if not block and not images and not force:
            return
        if not self.analyzer:
            return

        if self.on_pending_images:
            try:
                self.on_pending_images(0)
            except Exception:
                pass

        self._analyzing = True
        self._notify_status("analizando")
        log(
            f"[Copilot] Analizando bloque de {len(block)} chars"
            + (f" + {len(images)} imagen(es)" if images else "")
        )
        try:
            update = self.analyzer.analyze_block(self.state, block, images=images)
            if update:
                self.state.merge_update(update)
                log(f"[Copilot] Estado actualizado. Tema: {self.state.tema_actual[:60]}")
                if self.on_state_update:
                    try:
                        self.on_state_update(self.state)
                    except Exception as e:
                        log(f"[Copilot] on_state_update fallo: {e}")
            self._notify_status("listo")
        except Exception as e:
            log(f"[Copilot] analisis fallo: {e}")
            self._notify_status("error")
        finally:
            self._analyzing = False

    def _notify_status(self, status: str):
        if self.on_status:
            try:
                self.on_status(status)
            except Exception:
                pass

    def get_full_transcript(self) -> str:
        with self._lock:
            return "\n".join(self.full_transcript)
