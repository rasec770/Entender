"""Cliente AssemblyAI Universal-Streaming v3.

El SDK assemblyai==0.64 todavia expone RealtimeTranscriber, pero su endpoint
legacy fue dado de baja (HTTP 404). Aqui nos conectamos directo al endpoint
nuevo `wss://streaming.assemblyai.com/v3/ws` con websocket-client.

Mensajes que envia el server (JSON):
  - { type: "Begin", id, expires_at }
  - { type: "Turn", transcript, end_of_turn, end_of_turn_confidence, ... }
  - { type: "Termination", audio_duration_seconds, ... }

Audio que esperamos enviar: binary frames de PCM 16-bit mono 16kHz.
"""
import json
import threading
from typing import Callable, Optional
from urllib.parse import urlencode

import websocket  # type: ignore

from ..config import settings
from .logbus import log
from .cost_tracker import CostTracker


WS_URL = "wss://streaming.assemblyai.com/v3/ws"
DEFAULT_PROMPT = (
    "Transcribe Spanish. Transcribe verbatim with standard punctuation. "
    "Include filler words and incomplete utterances. "
    "If English or other languages appear mixed in, transcribe them as-is."
)


class StreamingTranscriber:
    """Cliente WS de AssemblyAI v3.

    `label` es una etiqueta fija de la pista ("Yo", "Otros", ...). Cuando
    abrimos dos transcribers paralelos (uno para mic, otro para loopback
    del sistema) cada uno trae solo una voz, asi que el label fijo es
    una "diarizacion" 100% confiable sin pagar nada extra.
    """

    def __init__(
        self,
        on_partial: Optional[Callable[[str, str], None]] = None,
        on_final: Optional[Callable[[str, str], None]] = None,
        sample_rate: int = 16000,
        api_key: Optional[str] = None,
        format_turns: bool = True,
        speech_model: str = "u3-rt-pro",
        prompt: Optional[str] = DEFAULT_PROMPT,
        cost_tracker: Optional[CostTracker] = None,
        label: str = "?",
        speaker_labels: bool = False,
        max_speakers: Optional[int] = None,
    ):
        self.on_partial = on_partial
        self.on_final = on_final
        self.sample_rate = sample_rate
        self.api_key = api_key or settings.ASSEMBLYAI_API_KEY
        if not self.api_key:
            raise RuntimeError("Falta ASSEMBLYAI_API_KEY para streaming.")
        self.format_turns = format_turns
        self.speech_model = speech_model
        self.prompt = prompt
        self.cost_tracker = cost_tracker
        self.label = label
        self.speaker_labels = speaker_labels
        self.max_speakers = max_speakers

        self._ws: Optional[websocket.WebSocketApp] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._connected = False
        self._bytes_fed = 0
        self._feed_log_every = 16000 * 2 * 5  # ~5s de audio 16k mono
        self._last_partial = ""
        # AssemblyAI v3 requiere chunks de 50-1000 ms. Acumulamos a ~100 ms
        # (3200 bytes a 16k mono 16-bit) antes de enviar.
        self._send_buffer = bytearray()
        self._min_send_bytes = int(self.sample_rate * 2 * 0.1)

    def _build_url(self) -> str:
        params = {
            "sample_rate": self.sample_rate,
            "format_turns": "true" if self.format_turns else "false",
        }
        if self.speech_model:
            params["speech_model"] = self.speech_model
        if self.prompt:
            params["prompt"] = self.prompt
        if self.speaker_labels:
            params["speaker_labels"] = "true"
            if self.max_speakers:
                params["max_speakers"] = self.max_speakers
        return f"{WS_URL}?{urlencode(params)}"

    def _on_open(self, ws):
        self._connected = True
        log("[Streaming] WebSocket conectado")

    def _on_message(self, ws, message):
        try:
            data = json.loads(message)
        except Exception as e:
            log(f"[Streaming] mensaje no-JSON: {e}")
            return

        msg_type = data.get("type")
        if msg_type == "Begin":
            log(f"[Streaming] Sesion iniciada: {data.get('id')}")
        elif msg_type == "Turn":
            transcript = (data.get("transcript") or "").strip()
            if not transcript:
                return
            end_of_turn = data.get("end_of_turn", False)
            # Combinacion de etiquetas:
            #   - label fijo de la pista (Yo / Otros)  -> separa mic de loopback
            #   - speaker_label del server (A, B, ...) -> separa voces remotas
            # Resultado: "Yo", "Otros", "Otros:A", "Otros:B", "A", segun lo que
            # tengamos. UNKNOWN del server (segmentos < 1s) se ignora.
            server_label = data.get("speaker_label")
            if server_label == "UNKNOWN":
                server_label = None
            if server_label and self.label and self.label != "?":
                speaker = f"{self.label}:{server_label}"
            else:
                speaker = server_label or self.label or "?"
            if end_of_turn:
                log(f"[Streaming:{self.label}] FINAL [{speaker}]: {transcript[:120]}")
                if self.on_final:
                    self.on_final(transcript, speaker)
                self._last_partial = ""
            else:
                if transcript != self._last_partial:
                    self._last_partial = transcript
                    if self.on_partial:
                        self.on_partial(transcript, speaker)
        elif msg_type == "Termination":
            log(f"[Streaming] Sesion terminada. {data.get('audio_duration_seconds', 0):.1f}s procesados")
        elif msg_type == "Error":
            err = data.get("error") or data.get("message") or data
            log(f"[Streaming] SERVER ERROR: {err}")
        else:
            log(f"[Streaming] msg desconocido ({msg_type}): {json.dumps(data)[:200]}")

    def _on_error(self, ws, error):
        log(f"[Streaming] Error WS: {error}")
        self._connected = False

    def _on_close(self, ws, status_code, msg):
        self._connected = False
        log(f"[Streaming] WebSocket cerrado (status={status_code}, msg={msg})")

    def start(self):
        with self._lock:
            if self._ws is not None:
                return
            url = self._build_url()
            log(f"[Streaming] Conectando a {url}")
            self._ws = websocket.WebSocketApp(
                url,
                header={"Authorization": self.api_key}, # type: ignore
                on_open=self._on_open,
                on_message=self._on_message,
                on_error=self._on_error,
                on_close=self._on_close,
            )
            self._thread = threading.Thread(
                target=self._ws.run_forever,
                kwargs={"ping_interval": 15, "ping_timeout": 10},
                daemon=True,
            )
            self._thread.start()

    def feed(self, pcm_bytes: bytes):
        if not self._ws or not self._connected:
            return
        self._send_buffer.extend(pcm_bytes)
        if len(self._send_buffer) < self._min_send_bytes:
            return
        chunk = bytes(self._send_buffer)
        self._send_buffer.clear()
        try:
            self._ws.send(chunk, opcode=websocket.ABNF.OPCODE_BINARY)
            prev = self._bytes_fed
            self._bytes_fed += len(chunk)
            if self.cost_tracker:
                chunk_seconds = len(chunk) / (self.sample_rate * 2)
                self.cost_tracker.add_audio_seconds(chunk_seconds)
            if self._bytes_fed // self._feed_log_every != prev // self._feed_log_every:
                seconds = self._bytes_fed / (self.sample_rate * 2)
                log(f"[Streaming] {seconds:.1f}s de audio enviado")
        except Exception as e:
            log(f"[Streaming] feed fallo: {e}")

    def stop(self):
        with self._lock:
            if self._ws is None:
                return
            try:
                self._ws.send(json.dumps({"type": "Terminate"}))
            except Exception:
                pass
            try:
                self._ws.close()
            except Exception as e:
                log(f"[Streaming] close fallo: {e}")
            self._ws = None
            self._connected = False
            self._thread = None
