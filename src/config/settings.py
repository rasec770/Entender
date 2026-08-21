"""Configuracion global y gestion de las API keys del aplicativo.

Este modulo es el UNICO lugar donde se leen las API keys: el resto del codigo
las consume como `settings.NOMBRE_API_KEY` (nunca con os.getenv suelto), de
modo que puedan actualizarse en caliente desde la pestana Ajustes de la
interfaz, que las persiste en el archivo .env.
"""
import os
import sys
from dotenv import load_dotenv


def env_path():
    """Ruta del .env: junto al .exe si esta congelado, si no en la raiz del repo."""
    if getattr(sys, "frozen", False):
        return os.path.join(os.path.dirname(sys.executable), ".env")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")


# Alias historico (se usaba antes de exponer env_path publicamente).
_env_path = env_path


load_dotenv(env_path())

CHUNK_SIZE = 2048
MIC_GAIN = 2.0

# Descripcion de cada key: la interfaz construye su formulario a partir de esto,
# asi agregar un proveedor nuevo no obliga a tocar la GUI.
API_KEYS = (
    {
        "var": "ANTHROPIC_API_KEY",
        "label": "Anthropic (Claude)",
        "detail": "Copiloto en vivo, chat y resumen final de la sesión.",
        "url": "https://console.anthropic.com/settings/keys",
    },
    {
        "var": "ASSEMBLYAI_API_KEY",
        "label": "AssemblyAI",
        "detail": "Transcripción en vivo y transcripción final del audio.",
        "url": "https://www.assemblyai.com/app/api-keys",
    },
    {
        "var": "OPENROUTER_API_KEY",
        "label": "OpenRouter",
        "detail": "Análisis posterior de la sesión grabada.",
        "url": "https://openrouter.ai/keys",
    },
)

API_KEY_VARS = tuple(spec["var"] for spec in API_KEYS)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ASSEMBLYAI_API_KEY = os.getenv("ASSEMBLYAI_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")


def get_api_key(var: str) -> str:
    """Valor actual de una key (cadena vacia si no esta configurada)."""
    return (globals().get(var) or "") if var in API_KEY_VARS else ""


def get_api_keys() -> dict:
    """Todas las keys conocidas, en el orden en que se muestran en la interfaz."""
    return {var: get_api_key(var) for var in API_KEY_VARS}


def missing_api_keys() -> list:
    """Keys declaradas que todavia no tienen valor."""
    return [var for var in API_KEY_VARS if not get_api_key(var)]


def _apply_api_key(var: str, value: str):
    """Refresca el valor en memoria y en el entorno del proceso."""
    globals()[var] = value
    if value:
        os.environ[var] = value
    else:
        os.environ.pop(var, None)


def save_api_keys(values: dict) -> str:
    """Persiste las keys en el .env y las aplica en caliente.

    Respeta el resto del archivo (otras variables y comentarios): solo reescribe
    las lineas de las keys recibidas y agrega al final las que falten. Un valor
    vacio borra la key. Devuelve la ruta del .env escrito.
    """
    pending = {
        var: (values.get(var) or "").strip()
        for var in API_KEY_VARS
        if var in values
    }
    if not pending:
        return env_path()

    requested = dict(pending)
    path = env_path()

    lines = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()

    out = []
    written = set()
    for line in lines:
        stripped = line.lstrip()
        if "=" in stripped and not stripped.startswith("#"):
            var = stripped.split("=", 1)[0].strip()
            if var in requested:
                if var in written:
                    # Linea duplicada de una key que ya reescribimos: la
                    # descartamos para que no pise el valor nuevo.
                    continue
                out.append(f"{var}={pending.pop(var)}")
                written.add(var)
                continue
        out.append(line)

    for var, value in pending.items():
        out.append(f"{var}={value}")

    content = "\n".join(out).strip("\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write(content + "\n" if content else "")

    for var, value in requested.items():
        _apply_api_key(var, value)

    return path
