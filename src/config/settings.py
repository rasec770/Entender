import os
import sys
from dotenv import load_dotenv


def _env_path():
    if getattr(sys, "frozen", False):
        return os.path.join(os.path.dirname(sys.executable), ".env")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")


load_dotenv(_env_path())

CHUNK_SIZE = 2048
MIC_GAIN = 2.0
ASSEMBLYAI_API_KEY = os.getenv("ASSEMBLYAI_API_KEY", "27222f8248e149739e5ee2fb394c6f42")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "TU_API_KEY_AQUI")
