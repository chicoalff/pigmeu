from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, HttpUrl, field_validator, model_validator

from src.models.enums import ArticleStatus, CredentialService, SubmissionStatus


class PaginationQuery(BaseModel):
    skip: int = Field(default=0, ge=0)
    limit: int = Field(default=20, ge=1, le=100)


class SubmissionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    author_name: str = Field(min_length=1, max_length=200)
    amazon_url: HttpUrl
    goodreads_url: HttpUrl | None = None
    author_site: HttpUrl | None = None
    other_links: list[HttpUrl] = Field(default_factory=list)
    textual_information: str | None = Field(default=None, max_length=10000)

    run_immediately: bool = True
    schedule_execution: datetime | None = None

    main_category: str | None = Field(default=None, max_length=120)
    article_status: ArticleStatus = ArticleStatus.DRAFT
    user_approval_required: bool = False

    @model_validator(mode="after")
    def validate_schedule(self) -> "SubmissionCreate":
        if not self.run_immediately and self.schedule_execution is None:
            raise ValueError("schedule_execution is required when run_immediately is false")
        return self


class SubmissionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    author_name: str | None = Field(default=None, min_length=1, max_length=200)
    amazon_url: HttpUrl | None = None
    goodreads_url: HttpUrl | None = None
    author_site: HttpUrl | None = None
    other_links: list[HttpUrl] | None = None
    textual_information: str | None = Field(default=None, max_length=10000)

    run_immediately: bool | None = None
    schedule_execution: datetime | None = None

    main_category: str | None = Field(default=None, max_length=120)
    article_status: ArticleStatus | None = None
    user_approval_required: bool | None = None


class SubmissionResponse(BaseModel):
    id: str
    title: str
    author_name: str
    amazon_url: str
    goodreads_url: str | None = None
    author_site: str | None = None
    other_links: list[str] = Field(default_factory=list)
    textual_information: str | None = None

    run_immediately: bool
    schedule_execution: datetime | None = None

    main_category: str | None = None
    article_status: ArticleStatus | None = None
    user_approval_required: bool = False

    status: SubmissionStatus
    current_step: str | None = None
    attempts: dict[str, int] = Field(default_factory=dict)
    errors: list[dict[str, Any]] = Field(default_factory=list)

    created_at: datetime
    updated_at: datetime


class SubmissionListResponse(BaseModel):
    items: list[SubmissionResponse]
    total: int
    skip: int
    limit: int


class PromptCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    purpose: str = Field(min_length=1, max_length=200)
    short_description: str | None = Field(default=None, max_length=400)
    system_prompt: str = Field(min_length=1)
    user_prompt: str = Field(min_length=1)
    model_id: str = Field(default="gpt-4o-mini", max_length=120)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2000, ge=64, le=16000)
    version: int = Field(default=1, ge=1)
    active: bool = True


class PromptUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    purpose: str | None = Field(default=None, min_length=1, max_length=200)
    short_description: str | None = Field(default=None, max_length=400)
    system_prompt: str | None = None
    user_prompt: str | None = None
    model_id: str | None = Field(default=None, max_length=120)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=64, le=16000)
    version: int | None = Field(default=None, ge=1)
    active: bool | None = None


class PromptResponse(BaseModel):
    id: str
    name: str
    purpose: str
    short_description: str | None
    system_prompt: str
    user_prompt: str
    model_id: str
    temperature: float
    max_tokens: int
    version: int
    active: bool
    created_at: datetime
    updated_at: datetime


class PromptListResponse(BaseModel):
    items: list[PromptResponse]
    total: int
    skip: int
    limit: int


class CredentialCreate(BaseModel):
    service: CredentialService
    name: str = Field(min_length=1, max_length=200)
    secret: str = Field(min_length=1, max_length=5000)
    username_email: str | None = Field(default=None, max_length=200)
    active: bool = True


class CredentialUpdate(BaseModel):
    service: CredentialService | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    secret: str | None = Field(default=None, min_length=1, max_length=5000)
    username_email: str | None = Field(default=None, max_length=200)
    active: bool | None = None


class CredentialResponse(BaseModel):
    id: str
    service: CredentialService
    name: str
    username_email: str | None
    active: bool
    created_at: datetime
    updated_at: datetime
    last_used_at: datetime | None = None


class CredentialListResponse(BaseModel):
    items: list[CredentialResponse]
    total: int
    skip: int
    limit: int


class ApiMessage(BaseModel):
    status: str = "ok"
    message: str | None = None


class StatsResponse(BaseModel):
    totals_by_status: dict[str, int]
    total_submissions: int
    average_processing_seconds: float | None = None
    failures_by_step: dict[str, int] = Field(default_factory=dict)


class DraftArticlePayload(BaseModel):
    markdown: str = Field(min_length=1)


class RetryPayload(BaseModel):
    step: str | None = None


class TriggerResponse(BaseModel):
    status: str
    task_id: str | None = None
    submission_id: str


class PublishResponse(BaseModel):
    status: str
    submission_id: str
    wordpress_post_id: int | None = None
    wordpress_url: str | None = None


class TaskActionResponse(BaseModel):
    status: str
    submission_id: str


def to_iso_or_none(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)
