import os
from dotenv import load_dotenv

load_dotenv()

CHUNK_SIZE = 2048
MIC_GAIN = 2.0
ASSEMBLYAI_API_KEY = os.getenv("ASSEMBLYAI_API_KEY", "27222f8248e149739e5ee2fb394c6f42")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "TU_API_KEY_AQUI")
