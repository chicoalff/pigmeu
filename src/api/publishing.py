from __future__ import annotations

from fastapi import APIRouter

from src.models.schemas import TriggerResponse
from src.workers.publishing_tasks import publish_article_task

router = APIRouter(prefix="/publishing", tags=["Publishing"])


@router.post("/{submission_id}", response_model=TriggerResponse)
async def publish_submission(submission_id: str) -> TriggerResponse:
    task = publish_article_task.delay(submission_id=submission_id)
    return TriggerResponse(status="enqueued", task_id=task.id, submission_id=submission_id)


@router.get("/health", tags=["Health"])
async def publishing_health() -> dict[str, str]:
    return {"status": "ok", "module": "publishing"}
