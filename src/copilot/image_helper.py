"""Comprime y codifica imagenes para mandarlas a la API de Anthropic.

Claude acepta imagenes via content blocks de tipo image con source base64.
Las imagenes grandes (>1024 px) se redimensionan para reducir tokens visuales.
"""
import base64
import io
import os
from typing import Optional

from PIL import Image


MAX_DIMENSION = 1024
JPEG_QUALITY = 80


def encode_image_for_claude(path: str) -> Optional[dict]:
    """Devuelve el dict de content block que Claude espera, o None si falla.

    Formato esperado por Anthropic:
        {"type": "image",
         "source": {"type": "base64", "media_type": "image/jpeg", "data": "..."}}
    """
    if not os.path.isfile(path):
        return None
    try:
        with Image.open(path) as img:
            img.load()
            if img.mode in ("RGBA", "LA", "P"):
                img = img.convert("RGB")

            w, h = img.size
            scale = min(MAX_DIMENSION / w, MAX_DIMENSION / h, 1.0)
            if scale < 1.0:
                new_size = (int(w * scale), int(h * scale))
                img = img.resize(new_size, Image.LANCZOS)

            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
            data = base64.standard_b64encode(buf.getvalue()).decode("ascii")

        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": data,
            },
        }
    except Exception as e:
        print(f"[Copilot] No se pudo codificar imagen {path}: {e}")
        return None
