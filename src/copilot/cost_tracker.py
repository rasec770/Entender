"""Acumulador de costos de la sesion en vivo.

Tarifas tomadas de los precios publicos en mayo 2026:
- AssemblyAI Universal-3 Pro Streaming: $0.45/h = $0.000125/s
- Claude Haiku 4.5:    input $1.00 / output $5.00 por 1M tokens
                       cache write $1.25 / cache read $0.10 por 1M tokens
- Claude Sonnet 4.6:   input $3.00 / output $15.00 por 1M tokens

Si Anthropic o AssemblyAI cambian sus precios, ajustar las constantes aqui.
"""
from dataclasses import dataclass, field, asdict
import threading
import time


# USD por segundo de audio streaming (u3-rt-pro)
STREAMING_USD_PER_SECOND = 0.45 / 3600.0

# USD por token (no por millon) para cada categoria de Anthropic
HAIKU_INPUT  = 1.00  / 1_000_000
HAIKU_OUTPUT = 5.00  / 1_000_000
HAIKU_CACHE_WRITE = 1.25 / 1_000_000
HAIKU_CACHE_READ  = 0.10 / 1_000_000

SONNET_INPUT  = 3.00  / 1_000_000
SONNET_OUTPUT = 15.00 / 1_000_000


@dataclass
class CostBreakdown:
    # Streaming
    streaming_audio_seconds: float = 0.0
    streaming_usd: float = 0.0
    # Haiku (analisis incremental)
    haiku_calls: int = 0
    haiku_input_tokens: int = 0
    haiku_output_tokens: int = 0
    haiku_cache_write_tokens: int = 0
    haiku_cache_read_tokens: int = 0
    haiku_usd: float = 0.0
    # Sonnet (resumen final)
    sonnet_calls: int = 0
    sonnet_input_tokens: int = 0
    sonnet_output_tokens: int = 0
    sonnet_usd: float = 0.0
    # Meta
    started_at: float = field(default_factory=time.time)
    last_update: float = field(default_factory=time.time)

    @property
    def total_usd(self) -> float:
        return self.streaming_usd + self.haiku_usd + self.sonnet_usd

    def to_dict(self) -> dict:
        d = asdict(self)
        d["total_usd"] = round(self.total_usd, 6)
        d["streaming_usd"] = round(self.streaming_usd, 6)
        d["haiku_usd"] = round(self.haiku_usd, 6)
        d["sonnet_usd"] = round(self.sonnet_usd, 6)
        return d


class CostTracker:
    """Suma costos por sesion. Thread-safe."""

    def __init__(self, on_update=None):
        self._lock = threading.Lock()
        self._b = CostBreakdown()
        self.on_update = on_update

    @property
    def breakdown(self) -> CostBreakdown:
        with self._lock:
            return self._b

    def add_audio_seconds(self, seconds: float):
        with self._lock:
            self._b.streaming_audio_seconds += seconds
            self._b.streaming_usd += seconds * STREAMING_USD_PER_SECOND
            self._b.last_update = time.time()
        self._notify()

    def add_haiku_usage(self, input_tokens: int, output_tokens: int,
                        cache_creation_input_tokens: int = 0,
                        cache_read_input_tokens: int = 0):
        with self._lock:
            self._b.haiku_calls += 1
            # NOTA: en el SDK de Anthropic, input_tokens excluye los cached.
            # Sumamos las categorias por separado.
            self._b.haiku_input_tokens += input_tokens
            self._b.haiku_output_tokens += output_tokens
            self._b.haiku_cache_write_tokens += cache_creation_input_tokens
            self._b.haiku_cache_read_tokens += cache_read_input_tokens
            self._b.haiku_usd += (
                input_tokens * HAIKU_INPUT
                + output_tokens * HAIKU_OUTPUT
                + cache_creation_input_tokens * HAIKU_CACHE_WRITE
                + cache_read_input_tokens * HAIKU_CACHE_READ
            )
            self._b.last_update = time.time()
        self._notify()

    def add_sonnet_usage(self, input_tokens: int, output_tokens: int):
        with self._lock:
            self._b.sonnet_calls += 1
            self._b.sonnet_input_tokens += input_tokens
            self._b.sonnet_output_tokens += output_tokens
            self._b.sonnet_usd += (
                input_tokens * SONNET_INPUT + output_tokens * SONNET_OUTPUT
            )
            self._b.last_update = time.time()
        self._notify()

    def _notify(self):
        if self.on_update:
            try:
                self.on_update(self._b)
            except Exception:
                pass

    def reset(self):
        with self._lock:
            self._b = CostBreakdown()
