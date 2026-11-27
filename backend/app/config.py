"""Runtime settings.

Secrets come from the environment or from a .env file. Nothing in this
module hardcodes an API key.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> project root is two parents up from app/.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DATABASE_PATH = DATA_DIR / "jobmatch.db"


class Settings(BaseSettings):
    """Values that change between a laptop, a test run, and Docker."""

    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", PROJECT_ROOT / "backend" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = f"sqlite:///{DEFAULT_DATABASE_PATH.as_posix()}"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    # Tried in order when the main model is overloaded (HTTP 503) or rate limited (429).
    gemini_fallback_models: str = "gemini-3.7-flash,gemini-2.5-flash"
    serpapi_api_key: str = ""
    # New Google Jobs searches allowed. Cached repeats are free. 0 means no cap.
    serpapi_daily_limit: int = 20
    serpapi_monthly_limit: int = 250
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    semantic_weight: float = 0.60
    skill_weight: float = 0.30
    role_weight: float = 0.10


@lru_cache
def get_settings() -> Settings:
    return Settings()
