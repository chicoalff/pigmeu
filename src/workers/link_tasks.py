from __future__ import annotations

from typing import Any

from src.db.connection import get_db
from src.db.repositories import SubmissionRepository, SummaryRepository
from src.scrapers.link_finder import collect_submission_links
from src.scrapers.link_scraper import summarize_links
from src.workers.async_runner import run_async
from src.workers.worker import celery_app


def summarize_submission_links(submission: dict[str, Any]) -> list[dict[str, Any]]:
    links = collect_submission_links(submission)
    return summarize_links(links, max_links=5)


async def _summarize_links_async(submission_id: str) -> dict[str, Any]:
    db = await get_db()
    submission_repo = SubmissionRepository(db)
    summary_repo = SummaryRepository(db)

    submission = await submission_repo.get_by_id(submission_id)
    if not submission:
        return {"status": "not_found", "submission_id": submission_id, "items": 0}

    summaries = summarize_submission_links(submission)
    inserted = await summary_repo.create_many(submission_id=submission_id, summaries=summaries)
    return {"status": "ok", "submission_id": submission_id, "items": inserted}


@celery_app.task(name="summarize_links_task")
def summarize_links_task(submission_id: str) -> dict[str, Any]:
    return run_async(_summarize_links_async(submission_id))
