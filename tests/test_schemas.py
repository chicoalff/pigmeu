import pytest
from pydantic import ValidationError

from src.models.schemas import SubmissionCreate


def test_submission_create_requires_schedule_when_not_immediate() -> None:
    with pytest.raises(ValidationError):
        SubmissionCreate(
            title="Book",
            author_name="Author",
            amazon_url="https://amazon.com/book",
            run_immediately=False,
        )


def test_submission_create_valid_with_schedule() -> None:
    payload = SubmissionCreate(
        title="Book",
        author_name="Author",
        amazon_url="https://amazon.com/book",
        run_immediately=False,
        schedule_execution="2026-02-20T12:00:00Z",
    )
    assert payload.run_immediately is False
    assert payload.schedule_execution is not None
