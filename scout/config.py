"""All settings in one place, read from .env."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    model: str = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    fallback_model: str = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
    gemini_rpm: int = int(os.getenv("GEMINI_RPM", "8"))  # requests per minute, per model
    adzuna_app_id: str = os.getenv("ADZUNA_APP_ID", "")
    adzuna_app_key: str = os.getenv("ADZUNA_APP_KEY", "")
    min_relevant: int = int(os.getenv("MIN_RELEVANT", "15"))
    max_retries: int = int(os.getenv("MAX_RETRIES", "2"))
    batch_size: int = int(os.getenv("BATCH_SIZE", "25"))


settings = Settings()