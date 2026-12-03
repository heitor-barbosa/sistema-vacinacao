import os
from pathlib import Path

from dotenv import load_dotenv

# Lê o .env desta pasta. Variáveis já definidas no ambiente têm prioridade.
load_dotenv(Path(__file__).resolve().parent / ".env")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_MODO = os.getenv("TELEGRAM_MODO", "polling")
TELEGRAM_WEBHOOK_URL = os.getenv("TELEGRAM_WEBHOOK_URL", "")
TELEGRAM_WEBHOOK_SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
TELEGRAM_WEBHOOK_PORTA = int(os.getenv("TELEGRAM_WEBHOOK_PORTA", "8080"))

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000/api").rstrip("/")
BOT_API_KEY = os.getenv("BOT_API_KEY", "")
