import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

WORKSPACE = (ROOT / "workspace").resolve()
WORKSPACE.mkdir(exist_ok=True)
DB_PATH = Path(os.getenv("ULTRON_DB_PATH", str(ROOT / "ultron_memory.db"))).expanduser()
TOKEN = os.getenv("ULTRON_TOKEN", "")

# Groq is OpenAI-compatible, but text and vision use separate model settings.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
GROQ_VISION_MODEL = os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# Backwards-compatible aliases used by existing assistant modules.
OPENAI_API_KEY = GROQ_API_KEY
OPENAI_MODEL = GROQ_MODEL
OPENAI_BASE_URL = GROQ_BASE_URL

EDGE_TTS_VOICE = os.getenv("EDGE_TTS_VOICE", "en-US-GuyNeural")
YOUTUBE_CLIENT_SECRETS = ROOT / os.getenv("YOUTUBE_CLIENT_SECRETS", "credentials.json")
YOUTUBE_TOKEN_FILE = ROOT / os.getenv("YOUTUBE_TOKEN_FILE", "token.json")

# Meta Instagram Business Login (keep secrets in Render environment variables).
META_APP_ID = os.getenv("META_APP_ID", "")
META_APP_SECRET = os.getenv("META_APP_SECRET", "")
META_LOGIN_CONFIG_ID = os.getenv("META_LOGIN_CONFIG_ID", "")
META_REDIRECT_URI = os.getenv("META_REDIRECT_URI", "")
META_GRAPH_API_VERSION = os.getenv("META_GRAPH_API_VERSION", "v24.0")
META_TOKEN_ENCRYPTION_KEY = os.getenv("META_TOKEN_ENCRYPTION_KEY", "")

def app_allowlist():
    raw = os.getenv("APP_ALLOWLIST", "notepad.exe,calc.exe,explorer.exe")
    return {x.strip().lower() for x in raw.split(",") if x.strip()}
