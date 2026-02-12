from __future__ import annotations

from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError

from src.api.dependencies import get_submission_repo
from src.db.repositories import SubmissionRepository
from src.models.enums import SubmissionStatus
from src.models.schemas import SubmissionCreate, SubmissionResponse
from src.workers.worker import start_pipeline

router = APIRouter(prefix="/submit", tags=["Submissions"])


@router.post("", response_model=SubmissionResponse, status_code=status.HTTP_201_CREATED)
async def create_submission(
    submission: SubmissionCreate,
    submission_repo: SubmissionRepository = Depends(get_submission_repo),
) -> SubmissionResponse:
    duplicate_id = await submission_repo.check_duplicate(str(submission.amazon_url))
    if duplicate_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Submission already exists for this amazon_url: {duplicate_id}",
        )

    payload = submission.model_dump(mode="json")
    payload["amazon_url"] = str(submission.amazon_url)
    payload["goodreads_url"] = str(submission.goodreads_url) if submission.goodreads_url else None
    payload["author_site"] = str(submission.author_site) if submission.author_site else None
    payload["other_links"] = [str(link) for link in submission.other_links]
    payload["status"] = SubmissionStatus.PENDING_SCRAPE.value
    payload["current_step"] = "pending_scrape"

    try:
        submission_id = await submission_repo.create(payload)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submission already exists for this amazon_url",
        ) from exc

    if submission.run_immediately:
        task_result = start_pipeline.delay(submission_id=submission_id, amazon_url=str(submission.amazon_url))
    else:
        eta = submission.schedule_execution
        if eta is None:
            raise HTTPException(status_code=400, detail="schedule_execution is required")
        if eta.tzinfo is None:
            eta = eta.replace(tzinfo=timezone.utc)
        task_result = start_pipeline.apply_async(
            kwargs={"submission_id": submission_id, "amazon_url": str(submission.amazon_url)},
            eta=eta,
        )

    await submission_repo.update_fields(submission_id, {"orchestration_task_id": task_result.id})
    created = await submission_repo.get_by_id(submission_id)
    if not created:
        raise HTTPException(status_code=500, detail="Failed to fetch created submission")

    return SubmissionResponse(
        id=str(created["_id"]),
        title=created["title"],
        author_name=created["author_name"],
        amazon_url=created["amazon_url"],
        goodreads_url=created.get("goodreads_url"),
        author_site=created.get("author_site"),
        other_links=created.get("other_links", []),
        textual_information=created.get("textual_information"),
        run_immediately=created.get("run_immediately", True),
        schedule_execution=created.get("schedule_execution"),
        main_category=created.get("main_category"),
        article_status=created.get("article_status"),
        user_approval_required=created.get("user_approval_required", False),
        status=created.get("status", SubmissionStatus.PENDING_SCRAPE.value),
        current_step=created.get("current_step"),
        attempts=created.get("attempts", {}),
        errors=created.get("errors", []),
        created_at=created["created_at"],
        updated_at=created["updated_at"],
    )


@router.get("/health", tags=["Health"])
async def submit_health() -> dict[str, str]:
    return {"status": "ok", "module": "submit"}
