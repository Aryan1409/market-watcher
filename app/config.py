"""Application configuration loaded from environment / .env file."""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    alpha_vantage_api_key: str = "demo"
    stock_symbol: str = "RELIANCE.BSE"
    price_threshold_pct: float = 2.0
    poll_interval_minutes: int = 5
    database_url: str = "sqlite:///market_watcher.db"


settings = Settings()
