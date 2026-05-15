"""Convierte chunks PCM (sistema + mic, multicanal, sample-rate nativo) a
PCM 16k mono int16, formato que espera AssemblyAI streaming.

Mantiene un estado de resample para no romper la fase entre chunks.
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


class AudioStreamConverter:
    """Mezcla sistema+mic en mono y resamplea a 16k de forma stateful."""

    def __init__(self, source_rate: int, system_channels: int, mic_channels: int,
                 system_weight: float = 0.5, mic_weight: float = 0.5):
        self.source_rate = source_rate
        self.system_channels = system_channels
        self.mic_channels = mic_channels
        self.system_weight = system_weight
        self.mic_weight = mic_weight
        self._resample_state: Optional[tuple] = None

    def convert(self, system_data: bytes, mic_data: bytes) -> bytes:
        """Devuelve PCM 16k mono int16 listo para feed al transcriber."""
        sys_mono = to_mono_int16(system_data, self.system_channels)
        mic_mono = to_mono_int16(mic_data, self.mic_channels)

        n = min(len(sys_mono), len(mic_mono))
        if n == 0:
            return b""
        mixed = audioop.add(sys_mono[:n], mic_mono[:n], 2)

        if self.source_rate == TARGET_RATE:
            return mixed

        resampled, self._resample_state = audioop.ratecv(
            mixed, 2, 1, self.source_rate, TARGET_RATE, self._resample_state
        )
        return resampled

    def reset(self):
        self._resample_state = None
