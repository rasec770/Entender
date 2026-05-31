"""Convierte chunks PCM (multicanal, sample-rate nativo) a PCM 16k mono
int16, formato que espera AssemblyAI streaming.

Mantiene un estado de resample por instancia para no romper la fase entre
chunks. Hoy se usa una instancia por pista (mic / loopback de sistema)
para alimentar dos transcribers paralelos y diarizar por canal.
"""
import audioop
from typing import Optional


TARGET_RATE = 16000


def to_mono_int16(data: bytes, channels: int) -> bytes:
    """Reduce un bloque interleaved a mono promediando canales."""
    if channels <= 1:
        return data
    return audioop.tomono(data, 2, 0.5, 0.5) if channels == 2 else _avg_channels(data, channels)


def _avg_channels(data: bytes, channels: int) -> bytes:
    """Promedia N>2 canales reduciendo de a pares hasta llegar a mono."""
    while channels > 1:
        if channels % 2 == 0:
            data = audioop.tomono(data, 2, 0.5, 0.5)
            channels //= 2
        else:
            data = audioop.tomono(data, 2, 0.5, 0.5)
            channels = (channels + 1) // 2
    return data


class SingleStreamConverter:
    """Convierte UN solo stream (sys o mic) a 16k mono int16, stateful.

    Usado cuando levantamos dos `StreamingTranscriber` paralelos (uno por
    pista) para tener "diarizacion" por canal sin pagar diarizacion en el
    server. Cada instancia mantiene su propio estado de resample para no
    chasquear entre chunks.
    """

    def __init__(self, source_rate: int, channels: int):
        self.source_rate = source_rate
        self.channels = channels
        self._resample_state: Optional[tuple] = None

    def convert(self, data: bytes) -> bytes:
        if not data:
            return b""
        mono = to_mono_int16(data, self.channels)
        if self.source_rate == TARGET_RATE:
            return mono
        resampled, self._resample_state = audioop.ratecv(
            mono, 2, 1, self.source_rate, TARGET_RATE, self._resample_state
        )
        return resampled

    def reset(self):
        self._resample_state = None
