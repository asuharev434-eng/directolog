from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from directolog.config import get_settings

settings = get_settings()

celery_app = Celery("directolog", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.timezone = settings.timezone
celery_app.conf.beat_schedule = {
    "daily-optimizer": {
        "task": "directolog.workers.tasks.daily_optimizer",
        "schedule": crontab(hour=9, minute=0),
    }
}

import directolog.workers.tasks  # noqa: E402,F401
