"""Celery app & Beat schedule configuration (with local fallback when Celery isn't installed)."""

from app.core.config import get_settings

try:
    from celery import Celery
    from celery.schedules import crontab

    settings = get_settings()
    celery_app = Celery("nuvamos_workers", broker=settings.redis_url, backend=settings.redis_url)
    celery_app.conf.update(
        timezone="Asia/Kolkata",
        enable_utc=False,
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        beat_schedule={
            "daily-executive-digest": {
                "task": "nuvamos.send_daily_executive_digest",
                "schedule": crontab(hour=9, minute=0),
            },
            "statutory-deadline-sweep": {
                "task": "nuvamos.check_statutory_deadlines",
                "schedule": crontab(hour=8, minute=30),
            },
            "nightly-encrypted-backup": {
                "task": "nuvamos.run_encrypted_backup",
                "schedule": crontab(hour=2, minute=0),
            },
        },
    )
except ImportError:

    class _FallbackCelery:
        """Minimal stub so worker tasks remain importable in environments without Celery."""

        def task(self, name: str | None = None):
            def decorator(fn):
                fn.task_name = name or fn.__name__
                fn.delay = fn
                return fn

            return decorator

    celery_app = _FallbackCelery()

