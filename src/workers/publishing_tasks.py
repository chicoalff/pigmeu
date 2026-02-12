from __future__ import annotations

from typing import Any

from src.config import settings
from src.db.connection import get_db
from src.db.repositories import ArticleRepository, CredentialRepository, SubmissionRepository
from src.models.enums import SubmissionStatus
from src.scrapers.wordpress_client import WordPressClient
from src.workers.async_runner import run_async
from src.workers.article_structurer import markdown_to_html
from src.workers.worker import celery_app


async def _load_repositories():
    db = await get_db()
    return SubmissionRepository(db), ArticleRepository(db), CredentialRepository(db)


async def _resolve_wordpress_credentials(credential_repo: CredentialRepository) -> tuple[str | None, str | None, str | None]:
    credential = await credential_repo.get_active_by_service("wordpress")
    if not credential:
        return settings.wordpress_url, settings.wordpress_username, settings.wordpress_password

    secret = await credential_repo.get_decrypted_secret(str(credential["_id"]))
    await credential_repo.mark_used(str(credential["_id"]))
    return (
        settings.wordpress_url,
        credential.get("username_email") or settings.wordpress_username,
        secret or settings.wordpress_password,
    )


@celery_app.task(name="publish_article_task")
def publish_article_task(submission_id: str) -> dict[str, Any]:
    return run_async(_publish_article_async(submission_id))


async def _publish_article_async(submission_id: str) -> dict[str, Any]:
    submission_repo, article_repo, credential_repo = await _load_repositories()
    step = "publish_article"
    await submission_repo.increment_attempt(submission_id, step)

    submission = await submission_repo.get_by_id(submission_id)
    article = await article_repo.get_by_submission(submission_id)
    if not submission or not article:
        await submission_repo.add_error(submission_id, step, "submission_or_article_not_found")
        return {"status": "error", "submission_id": submission_id, "reason": "submission_or_article_not_found"}

    if submission.get("user_approval_required") and submission.get("status") not in {
        SubmissionStatus.APPROVED.value,
        SubmissionStatus.PUBLISHED.value,
    }:
        await submission_repo.add_error(submission_id, step, "approval_required_before_publishing")
        return {"status": "error", "submission_id": submission_id, "reason": "approval_required_before_publishing"}

    html = markdown_to_html(article.get("content_markdown", ""))
    await article_repo.update_fields(submission_id, {"content_html": html})

    wp_url, wp_username, wp_password = await _resolve_wordpress_credentials(credential_repo)
    client = WordPressClient(base_url=wp_url, username=wp_username, password=wp_password)
    result = client.publish_post(
        title=article.get("title") or submission["title"],
        content_html=html,
        status="publish",
    )
    await article_repo.update_publish_data(
        submission_id=submission_id,
        wordpress_post_id=int(result["id"]),
        wordpress_url=result.get("url") or "",
    )
    await submission_repo.update_status(
        submission_id,
        SubmissionStatus.PUBLISHED.value,
        current_step="published",
    )
    return {
        "status": "ok",
        "submission_id": submission_id,
        "wordpress_post_id": int(result["id"]),
        "wordpress_url": result.get("url"),
    }
