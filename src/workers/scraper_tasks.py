from __future__ import annotations

import logging
from typing import Any

from src.db.connection import get_db
from src.db.repositories import (
    BookRepository,
    CredentialRepository,
    KnowledgeBaseRepository,
    PromptRepository,
    SubmissionRepository,
)
from src.models.enums import SubmissionStatus
from src.scrapers.amazon import scrape_amazon_book
from src.scrapers.goodreads import scrape_goodreads_book
from src.workers.async_runner import run_async
from src.workers.article_structurer import build_fallback_context, extract_topics
from src.workers.link_tasks import summarize_submission_links
from src.workers.llm_utils import resolve_openai_api_key, run_chat_completion
from src.workers.worker import celery_app

logger = logging.getLogger(__name__)


async def _load_repositories():
    db = await get_db()
    return (
        SubmissionRepository(db),
        BookRepository(db),
        KnowledgeBaseRepository(db),
        PromptRepository(db),
        CredentialRepository(db),
    )


def _build_context_prompt(submission: dict[str, Any], book: dict[str, Any], link_summaries: list[dict[str, Any]]) -> str:
    links_text = "\n".join(
        f"- {item.get('title') or item.get('url')}: {item.get('summary')}" for item in link_summaries
    ) or "- Sem links adicionais."
    return (
        "Crie um contexto editorial em markdown para apoiar a escrita de review de livro.\n"
        f"Título: {submission.get('title')}\n"
        f"Autor: {submission.get('author_name')}\n"
        f"Descrição do livro: {book.get('description')}\n"
        f"Notas livres: {submission.get('textual_information')}\n"
        f"Links complementares resumidos:\n{links_text}\n"
        "Estruture com seções claras e objetivas."
    )


@celery_app.task(bind=True, name="scrape_amazon_task", max_retries=2, default_retry_delay=20)
def scrape_amazon_task(self, submission_id: str) -> dict[str, Any]:
    try:
        return run_async(_scrape_amazon_async(submission_id))
    except Exception as exc:
        raise self.retry(exc=exc)


async def _scrape_amazon_async(submission_id: str) -> dict[str, Any]:
    submission_repo, book_repo, *_ = await _load_repositories()
    step = "scrape_amazon"
    await submission_repo.increment_attempt(submission_id, step)
    await submission_repo.update_status(
        submission_id,
        SubmissionStatus.SCRAPING_AMAZON.value,
        current_step=step,
    )

    submission = await submission_repo.get_by_id(submission_id)
    if not submission:
        return {"status": "not_found", "submission_id": submission_id}

    try:
        scraped = scrape_amazon_book(str(submission["amazon_url"]))
        book_payload = {
            "title": scraped.get("title") or submission["title"],
            "author_name": submission["author_name"],
            "description": scraped.get("description"),
            "amazon_url": submission["amazon_url"],
            "amazon_data": scraped.get("amazon_data", {}),
            "goodreads_data": None,
        }
        book_id = await book_repo.create_or_update(submission_id, book_payload)
        await submission_repo.update_status(
            submission_id,
            SubmissionStatus.SCRAPING_GOODREADS.value,
            current_step="scrape_goodreads",
        )
        scrape_goodreads_task.delay(submission_id=submission_id)
        logger.info("scrape_amazon_done submission_id=%s book_id=%s", submission_id, book_id)
        return {"status": "ok", "submission_id": submission_id, "book_id": book_id}
    except Exception as exc:
        await submission_repo.add_error(submission_id, step, str(exc))
        await submission_repo.update_status(
            submission_id,
            SubmissionStatus.SCRAPING_FAILED.value,
            current_step="scraping_failed",
        )
        logger.exception("scrape_amazon_failed submission_id=%s", submission_id)
        raise


@celery_app.task(bind=True, name="scrape_goodreads_task", max_retries=2, default_retry_delay=20)
def scrape_goodreads_task(self, submission_id: str) -> dict[str, Any]:
    try:
        return run_async(_scrape_goodreads_async(submission_id))
    except Exception as exc:
        raise self.retry(exc=exc)


async def _scrape_goodreads_async(submission_id: str) -> dict[str, Any]:
    submission_repo, book_repo, *_ = await _load_repositories()
    step = "scrape_goodreads"
    await submission_repo.increment_attempt(submission_id, step)
    await submission_repo.update_status(
        submission_id,
        SubmissionStatus.SCRAPING_GOODREADS.value,
        current_step=step,
    )

    submission = await submission_repo.get_by_id(submission_id)
    if not submission:
        return {"status": "not_found", "submission_id": submission_id}

    book = await book_repo.get_by_submission(submission_id)
    if not book:
        book = {"title": submission["title"], "author_name": submission["author_name"]}

    try:
        goodreads_url = submission.get("goodreads_url")
        if goodreads_url:
            goodreads_data = scrape_goodreads_book(str(goodreads_url))
            merged = {
                **book,
                "goodreads_data": goodreads_data,
                "description": book.get("description") or goodreads_data.get("description"),
            }
            await book_repo.create_or_update(submission_id, merged)
    except Exception as exc:
        # Goodreads failure is non-blocking by requirement.
        await submission_repo.add_error(submission_id, step, f"non_blocking_goodreads_error: {exc}")

    await submission_repo.update_status(
        submission_id,
        SubmissionStatus.CONTEXT_GENERATION.value,
        current_step="generate_context",
    )
    generate_context_task.delay(submission_id=submission_id)
    return {"status": "ok", "submission_id": submission_id}


@celery_app.task(bind=True, name="generate_context_task", max_retries=1, default_retry_delay=20)
def generate_context_task(self, submission_id: str) -> dict[str, Any]:
    try:
        return run_async(_generate_context_async(submission_id))
    except Exception as exc:
        raise self.retry(exc=exc)


async def _generate_context_async(submission_id: str) -> dict[str, Any]:
    submission_repo, book_repo, kb_repo, prompt_repo, credential_repo = await _load_repositories()
    step = "generate_context"
    await submission_repo.increment_attempt(submission_id, step)
    await submission_repo.update_status(
        submission_id,
        SubmissionStatus.CONTEXT_GENERATION.value,
        current_step=step,
    )

    submission = await submission_repo.get_by_id(submission_id)
    if not submission:
        return {"status": "not_found", "submission_id": submission_id}

    book = await book_repo.get_by_submission(submission_id) or {
        "title": submission["title"],
        "author_name": submission["author_name"],
        "description": None,
    }
    link_summaries = summarize_submission_links(submission)

    prompt = await prompt_repo.get_active_by_purpose("context")
    llm_output: str | None = None

    credential = await credential_repo.get_active_by_service("openai")
    decrypted_secret = None
    if credential:
        decrypted_secret = await credential_repo.get_decrypted_secret(str(credential["_id"]))
        await credential_repo.mark_used(str(credential["_id"]))

    if prompt:
        llm_output = run_chat_completion(
            api_key=resolve_openai_api_key(decrypted_secret),
            system_prompt=prompt["system_prompt"],
            user_prompt=_build_context_prompt(submission, book, link_summaries),
            model_id=prompt.get("model_id", "gpt-4o-mini"),
            temperature=prompt.get("temperature", 0.7),
            max_tokens=prompt.get("max_tokens", 1800),
        )

    context_markdown = llm_output or build_fallback_context(
        title=submission["title"],
        author_name=submission["author_name"],
        textual_information=submission.get("textual_information"),
        book_description=book.get("description"),
        link_summaries=link_summaries,
    )
    topics = extract_topics(context_markdown)

    kb_id = await kb_repo.create_or_update(
        submission_id=submission_id,
        book_id=str(book["_id"]) if book.get("_id") else None,
        markdown_content=context_markdown,
        topics_index=topics,
    )
    await submission_repo.update_status(
        submission_id,
        SubmissionStatus.PENDING_ARTICLE.value,
        current_step="generate_article",
    )

    from src.workers.article_tasks import generate_article_task

    generate_article_task.delay(submission_id=submission_id)
    return {"status": "ok", "submission_id": submission_id, "knowledge_base_id": kb_id, "topics": topics}


@celery_app.task(name="retry_step_task")
def retry_step_task(submission_id: str, step: str | None = None) -> dict[str, Any]:
    return run_async(_retry_step_async(submission_id, step))


async def _retry_step_async(submission_id: str, step: str | None = None) -> dict[str, Any]:
    submission_repo, *_ = await _load_repositories()
    submission = await submission_repo.get_by_id(submission_id)
    if not submission:
        return {"status": "not_found", "submission_id": submission_id}

    target_step = step or submission.get("current_step") or "scrape_amazon"

    task_id: str | None = None
    if target_step in {"scrape_amazon", SubmissionStatus.SCRAPING_AMAZON.value}:
        task_id = scrape_amazon_task.delay(submission_id=submission_id).id
        target_step = "scrape_amazon"
    elif target_step in {"scrape_goodreads", SubmissionStatus.SCRAPING_GOODREADS.value}:
        task_id = scrape_goodreads_task.delay(submission_id=submission_id).id
        target_step = "scrape_goodreads"
    elif target_step in {"generate_context", SubmissionStatus.CONTEXT_GENERATION.value}:
        task_id = generate_context_task.delay(submission_id=submission_id).id
        target_step = "generate_context"
    elif target_step in {"generate_article", SubmissionStatus.PENDING_ARTICLE.value}:
        from src.workers.article_tasks import generate_article_task

        task_id = generate_article_task.delay(submission_id=submission_id).id
        target_step = "generate_article"
    elif target_step in {"validate_article", SubmissionStatus.ARTICLE_GENERATED.value}:
        from src.workers.article_tasks import validate_article_task

        task_id = validate_article_task.delay(submission_id=submission_id).id
        target_step = "validate_article"
    elif target_step in {"publish_article", SubmissionStatus.READY_FOR_REVIEW.value, SubmissionStatus.APPROVED.value}:
        from src.workers.publishing_tasks import publish_article_task

        task_id = publish_article_task.delay(submission_id=submission_id).id
        target_step = "publish_article"
    else:
        task_id = scrape_amazon_task.delay(submission_id=submission_id).id
        target_step = "scrape_amazon"

    await submission_repo.increment_attempt(submission_id, f"retry_{target_step}")
    return {"status": "enqueued", "submission_id": submission_id, "step": target_step, "task_id": task_id}
