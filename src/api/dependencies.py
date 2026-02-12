from __future__ import annotations

from fastapi import Depends

from src.db.connection import get_db
from src.db.repositories import (
    ArticleRepository,
    BookRepository,
    CredentialRepository,
    KnowledgeBaseRepository,
    PromptRepository,
    SubmissionRepository,
    SummaryRepository,
)


async def get_submission_repo(db=Depends(get_db)) -> SubmissionRepository:
    return SubmissionRepository(db)


async def get_book_repo(db=Depends(get_db)) -> BookRepository:
    return BookRepository(db)


async def get_kb_repo(db=Depends(get_db)) -> KnowledgeBaseRepository:
    return KnowledgeBaseRepository(db)


async def get_article_repo(db=Depends(get_db)) -> ArticleRepository:
    return ArticleRepository(db)


async def get_prompt_repo(db=Depends(get_db)) -> PromptRepository:
    return PromptRepository(db)


async def get_credential_repo(db=Depends(get_db)) -> CredentialRepository:
    return CredentialRepository(db)


async def get_summary_repo(db=Depends(get_db)) -> SummaryRepository:
    return SummaryRepository(db)
