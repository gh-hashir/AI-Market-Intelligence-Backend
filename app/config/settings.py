"""
Application Settings — loaded from .env via pydantic-settings.
All environment variables are accessed through the `settings` singleton.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # News API
    news_api_key: str
    news_api_base_url: str = "https://newsapi.org/v2"

    # MongoDB
    mongodb_uri: str
    database_name: str = "ai_market_intelligence"

    # Cache
    cache_ttl_seconds: int = 600  # 10 minutes

    # Scheduler
    scheduler_interval_minutes: int = 30

    # App metadata
    app_name: str = "AI Market Intelligence"
    app_version: str = "1.0.0"
    debug: bool = False


@lru_cache()
def get_settings() -> Settings:
    """Return cached Settings singleton."""
    return Settings()


settings = get_settings()
