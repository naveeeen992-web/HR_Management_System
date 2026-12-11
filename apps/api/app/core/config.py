"""Application settings loaded from environment variables or defaults."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for PeopleSync API and workers."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "PeopleSync API"
    app_version: str = "1.0.0"
    app_env: str = "development"
    api_prefix: str = "/api/v1"

    # Defaults to local async SQLite for zero-config dev; override with PostgreSQL 16 DSN in prod:
    # postgresql+asyncpg://nuvam:nuvam@postgres:5432/nuvamos
    database_url: str = "sqlite+aiosqlite:///./nuvamos_dev.db"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "nuvamos-dev-secret-change-in-production-32bytes"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    visiongate_webhook_secret: str = "vg-dev-webhook-secret"
    storage_bucket: str = "nuvamos-vault-prod"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    digest_recipients: list[str] = ["founder@nuvam.in"]
    whatsapp_webhook_url: str = ""


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()

