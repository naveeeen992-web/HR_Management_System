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
    allowed_office_bssids: list[str] = ["aa:bb:cc:dd:ee:01", "00:1a:2b:3c:4d:5e"]
    office_latitude: float = 11.0168
    office_longitude: float = 76.9558
    office_geofence_radius_meters: int = 350
    storage_bucket: str = "nuvamos-vault-prod"
    oci_s3_endpoint: str = ""
    oci_s3_region: str = "ap-hyderabad-1"
    oci_s3_access_key: str = ""
    oci_s3_secret_key: str = ""
    oci_namespace: str = ""

    resend_api_key: str = ""
    resend_from_email: str = "PeopleSync <noreply@peoplesync.in>"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    digest_recipients: list[str] = ["founder@nuvam.in"]
    whatsapp_webhook_url: str = ""
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    razorpay_webhook_secret: str = "rzp-dev-webhook-secret"
    auth_rate_limit_login: str = "10/minute"
    auth_rate_limit_register: str = "5/minute"


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()

