"""All settings in one place. Secrets come only from environment variables."""
import os
from pathlib import Path

import truststore
from dotenv import load_dotenv

# Verify certificates with the operating system's trusted list. Some antivirus
# programs add their own certificate there, which Python's own list does not have.
truststore.inject_into_ssl()

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

GEMINI_KEY = os.getenv("GEMINI_FDE_TALENT_HUNT_KEY", "").strip()
GEMINI_BASE_URL = os.getenv("GEMINI_BASE_URL", "https://fde-talent-hunt-geminikeys.onrender.com")
MCP_URL = os.getenv("ALUMNX_MCP_URL", "").strip()
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5433/postgres").strip()

ON_VERCEL = bool(os.getenv("VERCEL"))

CHAT_MODEL = "gemini-3.1-flash-lite"
EMBED_MODEL = "gemini-embedding-2"
EMBED_SIZE = 768

# US dollars per 1 million tokens: (input, output)
PRICES = {CHAT_MODEL: (0.25, 1.50), EMBED_MODEL: (0.20, 0.0)}
USD_TO_INR = 94.0

KB_FILE = ROOT / "backend" / "kb" / "knowledge_base.md"
FRONTEND_DIR = ROOT / "frontend" / "dist"

# The hunt key allows 30 requests a minute. Stay just under it.
LLM_CALLS_PER_MINUTE = 28
MESSAGES_PER_MINUTE = 10
MESSAGES_PER_DAY = 100
MAX_MESSAGE_CHARS = 1000
MAX_RESUME_BYTES = 4 * 1024 * 1024
