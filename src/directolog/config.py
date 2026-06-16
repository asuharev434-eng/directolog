from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    app_secret_key: str = "change-me-to-a-long-random-string"
    database_url: str = "postgresql+psycopg://directolog:directolog@localhost:5432/directolog"
    redis_url: str = "redis://localhost:6379/0"
    telegram_bot_token: str | None = None
    openai_api_key: str | None = None
    openai_model: str = "gpt-5.5"
    yandex_direct_api_url: str = "https://api.direct.yandex.com/json/v5/"
    yandex_direct_reports_url: str = "https://api.direct.yandex.com/json/v5/reports"
    yandex_metrika_api_url: str = "https://api-metrika.yandex.net"
    max_daily_budget: float = Field(default=5000, ge=0)
    max_bid_increase: float = Field(default=0.2, ge=0)
    max_changes_per_run: int = Field(default=30, ge=1)
    timezone: str = "Europe/Moscow"

    @property
    def is_local(self) -> bool:
        return self.app_env == "local"


@lru_cache
def get_settings() -> Settings:
    return Settings()
