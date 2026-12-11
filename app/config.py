import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

WORKSPACE = (ROOT / "workspace").resolve()
WORKSPACE.mkdir(exist_ok=True)
DB_PATH = ROOT / "ultron_memory.db"
TOKEN = os.getenv("ULTRON_TOKEN", "")
OPENAI_API_KEY = os.getenv("GROQ_API_KEY", "")
OPENAI_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
OPENAI_BASE_URL = "https://api.groq.com/openai/v1"
EDGE_TTS_VOICE = os.getenv("EDGE_TTS_VOICE", "en-US-GuyNeural")
YOUTUBE_CLIENT_SECRETS = ROOT / os.getenv("YOUTUBE_CLIENT_SECRETS", "credentials.json")
YOUTUBE_TOKEN_FILE = ROOT / os.getenv("YOUTUBE_TOKEN_FILE", "token.json")

def app_allowlist():
    raw = os.getenv("APP_ALLOWLIST", "notepad.exe,calc.exe,explorer.exe")
    return {x.strip().lower() for x in raw.split(",") if x.strip()}
