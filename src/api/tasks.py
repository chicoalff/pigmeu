from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.dependencies import (
    get_article_repo,
    get_book_repo,
    get_kb_repo,
    get_submission_repo,
)
from src.db.repositories import (
    ArticleRepository,
    BookRepository,
    KnowledgeBaseRepository,
    SubmissionRepository,
)
from src.models.enums import SubmissionStatus
from src.models.schemas import (
    DraftArticlePayload,
    RetryPayload,
    StatsResponse,
    SubmissionListResponse,
    SubmissionResponse,
    SubmissionUpdate,
    TaskActionResponse,
    TriggerResponse,
)
from src.workers.article_tasks import generate_article_task, validate_article_task
from src.workers.publishing_tasks import publish_article_task
from src.workers.scraper_tasks import generate_context_task, retry_step_task

router = APIRouter(prefix="/tasks", tags=["Tasks"])


def _json_safe(value):
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value


def _to_submission_response(doc: dict) -> SubmissionResponse:
    return SubmissionResponse(
        id=str(doc["_id"]),
        title=doc["title"],
        author_name=doc["author_name"],
        amazon_url=doc["amazon_url"],
        goodreads_url=doc.get("goodreads_url"),
        author_site=doc.get("author_site"),
        other_links=doc.get("other_links", []),
        textual_information=doc.get("textual_information"),
        run_immediately=doc.get("run_immediately", True),
        schedule_execution=doc.get("schedule_execution"),
        main_category=doc.get("main_category"),
        article_status=doc.get("article_status"),
        user_approval_required=doc.get("user_approval_required", False),
        status=doc.get("status", SubmissionStatus.PENDING_SCRAPE.value),
        current_step=doc.get("current_step"),
        attempts=doc.get("attempts", {}),
        errors=doc.get("errors", []),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


@router.get("/health", tags=["Health"])
async def tasks_health() -> dict[str, str]:
    return {"status": "ok", "module": "tasks"}


@router.get("", response_model=SubmissionListResponse)
async def list_tasks(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None),
    submission_repo: SubmissionRepository = Depends(get_submission_repo),
) -> SubmissionListResponse:
    rows, total = await submission_repo.list_all(skip=skip, limit=limit, status=status_filter, query_text=q)
    return SubmissionListResponse(items=[_to_submission_response(r) for r in rows], total=total, skip=skip, limit=limit)


@router.get("/{submission_id}", response_model=dict)
async def get_task(
    submission_id: str,
    submission_repo: SubmissionRepository = Depends(get_submission_repo),
    book_repo: BookRepository = Depends(get_book_repo),
    kb_repo: KnowledgeBaseRepository = Depends(get_kb_repo),
    article_repo: ArticleRepository = Depends(get_article_repo),
) -> dict:
    doc = await submission_repo.get_by_id(submission_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    book = await book_repo.get_by_submission(submission_id)
    kb = await kb_repo.get_by_submission(submission_id)
    article = await article_repo.get_by_submission(submission_id)

    return {
        "submission": _to_submission_response(doc),
        "book": _json_safe(book),
        "knowledge_base": _json_safe(kb),
        "article": _json_safe(article),
    }


@router.patch("/{submission_id}", response_model=TaskActionResponse)
async def update_task(
    submission_id: str,
    payload: SubmissionUpdate,
    submission_repo: SubmissionRepository = Depends(get_submission_repo),
) -> TaskActionResponse:
    doc = await submission_repo.get_by_id(submission_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    changes = payload.model_dump(exclude_none=True, mode="json")
    if not changes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields provided")

    updated = await submission_repo.update_fields(submission_id, changes)
    if not updated:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No changes applied")

    return TaskActionResponse(status="ok", submission_id=submission_id)


@router.delete("/{submission_id}", response_model=TaskActionResponse)
async def delete_task(
    submission_id: str,
    submission_repo: SubmissionRepository = Depends(get_submission_repo),
) -> TaskActionResponse:
    deleted = await submission_repo.soft_delete(submission_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return TaskActionResponse(status="deleted", submission_id=submission_id)


@router.post("/{submission_id}/generate_context", response_model=TriggerResponse)
async def trigger_generate_context(submission_id: str) -> TriggerResponse:
    task = generate_context_task.delay(submission_id=submission_id)
    return TriggerResponse(status="enqueued", task_id=task.id, submission_id=submission_id)


@router.post("/{submission_id}/generate_article", response_model=TriggerResponse)
async def trigger_generate_article(submission_id: str) -> TriggerResponse:
    task = generate_article_task.delay(submission_id=submission_id)
    return TriggerResponse(status="enqueued", task_id=task.id, submission_id=submission_id)


@router.post("/{submission_id}/draft_article", response_model=TaskActionResponse)
async def draft_article(
    submission_id: str,
    payload: DraftArticlePayload,
    article_repo: ArticleRepository = Depends(get_article_repo),
    submission_repo: SubmissionRepository = Depends(get_submission_repo),
) -> TaskActionResponse:
    existing = await article_repo.get_by_submission(submission_id)
    title = "Draft Article"
    if existing and existing.get("title"):
        title = existing["title"]
    else:
        sub = await submission_repo.get_by_id(submission_id)
        if sub:
            title = f"{sub['title']} — Review"

    await article_repo.create_or_update(
        submission_id=submission_id,
        book_id=existing.get("book_id") if existing else None,
        title=title,
        content_markdown=payload.markdown,
        content_html=None,
        status=SubmissionStatus.ARTICLE_GENERATED.value,
        validation_report={"source": "draft"},
    )
    validate_article_task.delay(submission_id=submission_id)
    return TaskActionResponse(status="ok", submission_id=submission_id)


@router.post("/{submission_id}/publish_article", response_model=TriggerResponse)
async def trigger_publish_article(submission_id: str) -> TriggerResponse:
    task = publish_article_task.delay(submission_id=submission_id)
    return TriggerResponse(status="enqueued", task_id=task.id, submission_id=submission_id)


@router.post("/{submission_id}/approve", response_model=TaskActionResponse)
async def approve_task(
    submission_id: str,
    submission_repo: SubmissionRepository = Depends(get_submission_repo),
) -> TaskActionResponse:
    doc = await submission_repo.get_by_id(submission_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    current_status = doc.get("status")
    if current_status not in {
        SubmissionStatus.READY_FOR_REVIEW.value,
        SubmissionStatus.ARTICLE_GENERATED.value,
        SubmissionStatus.APPROVED.value,
    }:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Task cannot be approved from status '{current_status}'",
        )

    await submission_repo.update_status(
        submission_id,
        SubmissionStatus.APPROVED.value,
        current_step="approved_by_user",
    )
    return TaskActionResponse(status="approved", submission_id=submission_id)


@router.post("/{submission_id}/reject", response_model=TaskActionResponse)
async def reject_task(
    submission_id: str,
    submission_repo: SubmissionRepository = Depends(get_submission_repo),
) -> TaskActionResponse:
    doc = await submission_repo.get_by_id(submission_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    await submission_repo.update_status(
        submission_id,
        SubmissionStatus.ARTICLE_GENERATED.value,
        current_step="rejected_by_user",
    )
    await submission_repo.add_error(submission_id, "approval", "rejected_by_user")
    return TaskActionResponse(status="rejected", submission_id=submission_id)


@router.post("/{submission_id}/retry", response_model=TriggerResponse)
async def retry_task(submission_id: str, payload: RetryPayload) -> TriggerResponse:
    task = retry_step_task.delay(submission_id=submission_id, step=payload.step)
    return TriggerResponse(status="enqueued", task_id=task.id, submission_id=submission_id)


@router.get("/stats/summary", response_model=StatsResponse)
async def get_stats(
    submission_repo: SubmissionRepository = Depends(get_submission_repo),
) -> StatsResponse:
    data = await submission_repo.stats()
    return StatsResponse(**data)
