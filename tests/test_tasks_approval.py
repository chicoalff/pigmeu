from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.dependencies import get_submission_repo
from src.api.tasks import router as tasks_router
from src.models.enums import SubmissionStatus


class FakeSubmissionRepo:
    def __init__(self, initial_status: str):
        self.doc = {
            "_id": "sub-1",
            "status": initial_status,
            "title": "Book",
            "author_name": "Author",
            "amazon_url": "https://amazon.com/dp/B0001",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
            "deleted_at": None,
        }
        self.updated_to = None

    async def get_by_id(self, submission_id: str):
        if submission_id != "sub-1":
            return None
        return self.doc

    async def update_status(self, submission_id: str, status: str, current_step: str | None = None, extra=None):
        self.updated_to = status
        self.doc["status"] = status
        self.doc["current_step"] = current_step
        return True

    async def add_error(self, submission_id: str, step: str, message: str):
        return None


def _client_with_repo(repo: FakeSubmissionRepo) -> TestClient:
    app = FastAPI()
    app.include_router(tasks_router)
    app.dependency_overrides[get_submission_repo] = lambda: repo
    return TestClient(app)


def test_approve_task_from_ready_for_review() -> None:
    repo = FakeSubmissionRepo(initial_status=SubmissionStatus.READY_FOR_REVIEW.value)
    client = _client_with_repo(repo)
    response = client.post("/tasks/sub-1/approve")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "approved"
    assert repo.updated_to == SubmissionStatus.APPROVED.value


def test_approve_task_invalid_status() -> None:
    repo = FakeSubmissionRepo(initial_status=SubmissionStatus.PENDING_SCRAPE.value)
    client = _client_with_repo(repo)
    response = client.post("/tasks/sub-1/approve")
    assert response.status_code == 409
