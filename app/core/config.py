from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    api_key: str = Field(default="change-me", alias="API_KEY")

    database_url: str = Field(alias="DATABASE_URL")
    rabbitmq_url: str = Field(alias="RABBITMQ_URL")

    outbox_poll_interval: float = Field(default=2, alias="OUTBOX_POLL_INTERVAL")
    webhook_timeout: float = Field(default=5, alias="WEBHOOK_TIMEOUT")
    webhook_retry_count: int = Field(default=3, alias="WEBHOOK_RETRY_COUNT")
    webhook_backoff_base: float = Field(default=1, alias="WEBHOOK_BACKOFF_BASE")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

