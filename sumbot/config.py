import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    telegram_token: str
    gemini_api_key: str
    gemini_model: str
    debounce_seconds: float = 4.0
    max_audio_bytes: int = 20 * 1024 * 1024


def load_settings() -> Settings:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash").strip() or "gemini-3.5-flash"
    missing = [
        name
        for name, value in (
            ("TELEGRAM_BOT_TOKEN", token),
            ("GEMINI_API_KEY", api_key),
        )
        if not value
    ]
    if missing:
        joined = ", ".join(missing)
        raise SystemExit(
            f"Thiếu {joined}. Copy .env.example thành .env rồi điền token BotFather và API key Gemini."
        )
    return Settings(telegram_token=token, gemini_api_key=api_key, gemini_model=model)
