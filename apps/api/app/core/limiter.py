"""slowapi rate limiter configured with Redis storage in production and memory fallback in dev/tests."""

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings


def rate_limit_key(request: Request) -> str:
    """Resolve client IP honoring X-Forwarded-For (Cloudflare Tunnel / Nginx)."""
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return get_remote_address(request)


def _storage_uri() -> str:
    settings = get_settings()
    if settings.app_env == "production" and settings.redis_url.startswith("redis://"):
        return settings.redis_url
    return "memory://"


def login_rate_limit() -> str:
    return get_settings().auth_rate_limit_login


def register_rate_limit() -> str:
    return get_settings().auth_rate_limit_register


limiter = Limiter(
    key_func=rate_limit_key,
    storage_uri=_storage_uri(),
    headers_enabled=False,
)
