"""Bus de logs in-memory del Copiloto.

Cada llamada a log() guarda el mensaje en un deque global y lo emite a los
listeners suscritos (la UI lo polea cada N ms para refrescar su consola).
"""
import time
import threading
from collections import deque
from typing import Callable

_LOCK = threading.Lock()
_BUFFER: deque = deque(maxlen=500)
_LISTENERS: list[Callable[[str], None]] = []


def log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line)
    with _LOCK:
        _BUFFER.append(line)
        listeners = list(_LISTENERS)
    for cb in listeners:
        try:
            cb(line)
        except Exception:
            pass


def subscribe(listener: Callable[[str], None]) -> None:
    with _LOCK:
        _LISTENERS.append(listener)


def snapshot() -> list[str]:
    with _LOCK:
        return list(_BUFFER)


def clear() -> None:
    with _LOCK:
        _BUFFER.clear()
