"""Application configuration loaded safely from environment variables."""

from functools import lru_cache
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")


class Settings:
    def __init__(self) -> None:
        self.app_env: str = os.getenv("APP_ENV", "development")
        if os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
            default_db = "sqlite:////tmp/agent_trio.db"
        else:
            default_db = f"sqlite:///{(BASE_DIR / 'agent_trio.db').as_posix()}"
        self.database_url: str = os.getenv("DATABASE_URL", default_db)
        raw_origins = os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        )
        self.cors_origins: list[str] = [
            origin.strip() for origin in raw_origins.split(",") if origin.strip()
        ]
        self.llm_provider: str = os.getenv("LLM_PROVIDER", "demo").lower()
        self.gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
        self.gemini_api_key_configured: bool = bool(self.gemini_api_key)
        self.anthropic_api_key_configured: bool = bool(os.getenv("ANTHROPIC_API_KEY", "").strip())

    @property
    def is_demo_mode(self) -> bool:
        if self.gemini_api_key_configured and self.llm_provider in {"gemini", "auto"}:
            return False
        if self.llm_provider == "anthropic" and self.anthropic_api_key_configured:
            return False
        return True

    @property
    def active_provider_label(self) -> str:
        if self.gemini_api_key_configured and self.llm_provider in {"gemini", "auto"}:
            return f"Gemini API ({self.gemini_model})"
        if self.llm_provider == "anthropic" and self.anthropic_api_key_configured:
            return "Claude API (Live)"
        return "Deterministic Demo Mode"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
