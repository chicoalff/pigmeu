from __future__ import annotations

from celery import Celery

from src.config import settings
from src.logger import configure_logging

configure_logging()

celery_app = Celery("pigmeu", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    broker_connection_retry_on_startup=True,
)


@celery_app.task(name="start_pipeline")
def start_pipeline(submission_id: str, amazon_url: str | None = None) -> dict:
    from src.workers.scraper_tasks import scrape_amazon_task

    task = scrape_amazon_task.delay(submission_id=submission_id)
    return {
        "status": "enqueued",
        "submission_id": submission_id,
        "task_id": task.id,
        "step": "scrape_amazon",
    }


# Ensure task registration when worker imports this module.
from src.workers import article_tasks, link_tasks, publishing_tasks, scraper_tasks  # noqa: E402,F401
