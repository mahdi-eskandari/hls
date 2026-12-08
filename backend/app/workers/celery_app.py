from celery import Celery

from app.core.config import settings

celery_app = Celery("downloader", broker=settings.redis_url, include=["app.workers.tasks"])

celery_app.conf.update(
    task_ignore_result=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=3300,
    task_time_limit=3600,
    timezone="UTC",
    beat_schedule={
        "cleanup-expired-files": {
            "task": "app.workers.tasks.cleanup_expired",
            "schedule": 900.0,  # هر 15 دقیقه
        }
    },
)
