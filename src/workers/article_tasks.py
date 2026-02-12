from __future__ import annotations

import logging
from typing import Any

from src.db.connection import get_db
from src.db.repositories import (
    ArticleRepository,
    BookRepository,
    CredentialRepository,
    KnowledgeBaseRepository,
    PromptRepository,
    SubmissionRepository,
)
from src.models.enums import SubmissionStatus
from src.workers.async_runner import run_async
from src.workers.article_structurer import (
    extract_topics,
    generate_fallback_article,
    validate_markdown_article,
)
from src.workers.llm_utils import resolve_openai_api_key, run_chat_completion
from src.workers.worker import celery_app

logger = logging.getLogger(__name__)


async def _load_repositories():
    db = await get_db()
    return (
        SubmissionRepository(db),
        BookRepository(db),
        KnowledgeBaseRepository(db),
        ArticleRepository(db),
        PromptRepository(db),
        CredentialRepository(db),
    )


def _build_article_prompt(submission: dict[str, Any], kb: dict[str, Any], topics: list[str]) -> str:
    topics_text = "\n".join([f"- {topic}" for topic in topics]) if topics else "- Sem tópicos definidos."
    return (
        "Escreva um artigo em markdown com estrutura SEO para review de livro.\n"
        "Regras: exatamente 1 H1, múltiplos H2 e H3 quando apropriado.\n"
        f"Título do livro: {submission.get('title')}\n"
        f"Autor: {submission.get('author_name')}\n"
        f"Tópicos orientadores:\n{topics_text}\n"
        f"Contexto base:\n{kb.get('markdown_content')}\n"
    )


@celery_app.task(name="extract_topics_task")
def extract_topics_task(submission_id: str) -> dict[str, Any]:
    return run_async(_extract_topics_async(submission_id))


async def _extract_topics_async(submission_id: str) -> dict[str, Any]:
    submission_repo, _, kb_repo, _, _, _ = await _load_repositories()
    kb = await kb_repo.get_by_submission(submission_id)
    if not kb:
        await submission_repo.add_error(submission_id, "extract_topics", "knowledge_base not found")
        return {"status": "error", "submission_id": submission_id, "reason": "knowledge_base_not_found"}

    topics = extract_topics(kb.get("markdown_content", ""), count=3)
    await kb_repo.create_or_update(
        submission_id=submission_id,
        book_id=kb.get("book_id"),
        markdown_content=kb.get("markdown_content", ""),
        topics_index=topics,
    )
    return {"status": "ok", "submission_id": submission_id, "topics": topics}


@celery_app.task(bind=True, name="generate_article_task", max_retries=1, default_retry_delay=20)
def generate_article_task(self, submission_id: str) -> dict[str, Any]:
    try:
        return run_async(_generate_article_async(submission_id))
    except Exception as exc:
        raise self.retry(exc=exc)


async def _generate_article_async(submission_id: str) -> dict[str, Any]:
    submission_repo, book_repo, kb_repo, article_repo, prompt_repo, credential_repo = await _load_repositories()
    step = "generate_article"
    await submission_repo.increment_attempt(submission_id, step)
    await submission_repo.update_status(
        submission_id,
        SubmissionStatus.PENDING_ARTICLE.value,
        current_step=step,
    )

    submission = await submission_repo.get_by_id(submission_id)
    if not submission:
        return {"status": "not_found", "submission_id": submission_id}

    book = await book_repo.get_by_submission(submission_id) or {
        "title": submission["title"],
        "author_name": submission["author_name"],
    }
    kb = await kb_repo.get_by_submission(submission_id)
    if not kb:
        await submission_repo.add_error(submission_id, step, "knowledge_base_not_found")
        return {"status": "error", "submission_id": submission_id, "reason": "knowledge_base_not_found"}

    topics = kb.get("topics_index") or extract_topics(kb.get("markdown_content", ""), count=3)
    await kb_repo.create_or_update(
        submission_id=submission_id,
        book_id=kb.get("book_id"),
        markdown_content=kb.get("markdown_content", ""),
        topics_index=topics,
    )

    prompt = await prompt_repo.get_active_by_purpose("article")
    credential = await credential_repo.get_active_by_service("openai")
    decrypted_secret = None
    if credential:
        decrypted_secret = await credential_repo.get_decrypted_secret(str(credential["_id"]))
        await credential_repo.mark_used(str(credential["_id"]))

    llm_markdown: str | None = None
    if prompt:
        llm_markdown = run_chat_completion(
            api_key=resolve_openai_api_key(decrypted_secret),
            system_prompt=prompt["system_prompt"],
            user_prompt=_build_article_prompt(submission, kb, topics),
            model_id=prompt.get("model_id", "gpt-4o-mini"),
            temperature=prompt.get("temperature", 0.7),
            max_tokens=prompt.get("max_tokens", 2000),
        )

    markdown = llm_markdown or generate_fallback_article(
        title=book.get("title") or submission["title"],
        author_name=book.get("author_name") or submission["author_name"],
        context_markdown=kb.get("markdown_content", ""),
        topics=topics,
    )

    article_id = await article_repo.create_or_update(
        submission_id=submission_id,
        book_id=kb.get("book_id"),
        title=f"{submission['title']} - Review",
        content_markdown=markdown,
        content_html=None,
        status=SubmissionStatus.ARTICLE_GENERATED.value,
        validation_report={"state": "pending"},
    )

    await submission_repo.update_status(
        submission_id,
        SubmissionStatus.ARTICLE_GENERATED.value,
        current_step="validate_article",
    )
    validate_article_task.delay(submission_id=submission_id)

    logger.info("generate_article_done submission_id=%s article_id=%s", submission_id, article_id)
    return {"status": "ok", "submission_id": submission_id, "article_id": article_id}


@celery_app.task(name="validate_article_task")
def validate_article_task(submission_id: str) -> dict[str, Any]:
    return run_async(_validate_article_async(submission_id))


async def _validate_article_async(submission_id: str) -> dict[str, Any]:
    submission_repo, _, _, article_repo, _, _ = await _load_repositories()
    step = "validate_article"
    await submission_repo.increment_attempt(submission_id, step)

    submission = await submission_repo.get_by_id(submission_id)
    article = await article_repo.get_by_submission(submission_id)
    if not submission or not article:
        await submission_repo.add_error(submission_id, step, "article_not_found")
        return {"status": "error", "submission_id": submission_id, "reason": "article_not_found"}

    report = validate_markdown_article(article.get("content_markdown", ""))
    article_status = SubmissionStatus.READY_FOR_REVIEW.value if report["valid"] else SubmissionStatus.ARTICLE_GENERATED.value
    await article_repo.update_fields(
        submission_id,
        {"validation_report": report, "status": article_status},
    )

    if report["valid"]:
        next_status = (
            SubmissionStatus.READY_FOR_REVIEW.value
            if submission.get("user_approval_required", False)
            else SubmissionStatus.APPROVED.value
        )
        await submission_repo.update_status(
            submission_id,
            next_status,
            current_step="validation_passed",
        )
    else:
        await submission_repo.update_status(
            submission_id,
            SubmissionStatus.ARTICLE_GENERATED.value,
            current_step="validation_failed",
        )
        await submission_repo.add_error(
            submission_id,
            step,
            "validation_failed: " + "; ".join(report.get("violations", [])),
        )

    return {"status": "ok", "submission_id": submission_id, "report": report}
