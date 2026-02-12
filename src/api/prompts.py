from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.dependencies import get_prompt_repo
from src.db.repositories import PromptRepository
from src.models.schemas import (
    ApiMessage,
    PromptCreate,
    PromptListResponse,
    PromptResponse,
    PromptUpdate,
)

router = APIRouter(prefix="/prompts", tags=["Prompts"])


def _to_prompt_response(doc: dict) -> PromptResponse:
    return PromptResponse(
        id=str(doc["_id"]),
        name=doc["name"],
        purpose=doc["purpose"],
        short_description=doc.get("short_description"),
        system_prompt=doc["system_prompt"],
        user_prompt=doc["user_prompt"],
        model_id=doc.get("model_id", "gpt-4o-mini"),
        temperature=doc.get("temperature", 0.7),
        max_tokens=doc.get("max_tokens", 2000),
        version=doc.get("version", 1),
        active=doc.get("active", True),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


@router.post("", response_model=PromptResponse, status_code=status.HTTP_201_CREATED)
async def create_prompt(
    payload: PromptCreate,
    prompt_repo: PromptRepository = Depends(get_prompt_repo),
) -> PromptResponse:
    prompt_id = await prompt_repo.create(payload.model_dump(mode="json"))
    created = await prompt_repo.get_by_id(prompt_id)
    if not created:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create prompt")
    return _to_prompt_response(created)


@router.get("", response_model=PromptListResponse)
async def list_prompts(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    active: bool | None = Query(default=None),
    purpose: str | None = Query(default=None),
    q: str | None = Query(default=None),
    prompt_repo: PromptRepository = Depends(get_prompt_repo),
) -> PromptListResponse:
    rows, total = await prompt_repo.list_all(skip=skip, limit=limit, active=active, purpose=purpose, query_text=q)
    return PromptListResponse(items=[_to_prompt_response(item) for item in rows], total=total, skip=skip, limit=limit)


@router.get("/{prompt_id}", response_model=PromptResponse)
async def get_prompt(
    prompt_id: str,
    prompt_repo: PromptRepository = Depends(get_prompt_repo),
) -> PromptResponse:
    doc = await prompt_repo.get_by_id(prompt_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt not found")
    return _to_prompt_response(doc)


@router.patch("/{prompt_id}", response_model=PromptResponse)
async def update_prompt(
    prompt_id: str,
    payload: PromptUpdate,
    prompt_repo: PromptRepository = Depends(get_prompt_repo),
) -> PromptResponse:
    current = await prompt_repo.get_by_id(prompt_id)
    if not current:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt not found")

    changes = payload.model_dump(exclude_none=True, mode="json")
    if not changes:
        return _to_prompt_response(current)

    await prompt_repo.update(prompt_id, changes)
    updated = await prompt_repo.get_by_id(prompt_id)
    if not updated:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update prompt")
    return _to_prompt_response(updated)


@router.delete("/{prompt_id}", response_model=ApiMessage)
async def delete_prompt(
    prompt_id: str,
    prompt_repo: PromptRepository = Depends(get_prompt_repo),
) -> ApiMessage:
    deleted = await prompt_repo.soft_delete(prompt_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt not found")
    return ApiMessage(status="deleted", message="Prompt soft deleted")


@router.post("/{prompt_id}/activate", response_model=ApiMessage)
async def activate_prompt(
    prompt_id: str,
    prompt_repo: PromptRepository = Depends(get_prompt_repo),
) -> ApiMessage:
    doc = await prompt_repo.get_by_id(prompt_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt not found")
    await prompt_repo.update(prompt_id, {"active": True})
    return ApiMessage(status="ok", message="Prompt activated")


@router.post("/{prompt_id}/deactivate", response_model=ApiMessage)
async def deactivate_prompt(
    prompt_id: str,
    prompt_repo: PromptRepository = Depends(get_prompt_repo),
) -> ApiMessage:
    doc = await prompt_repo.get_by_id(prompt_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prompt not found")
    await prompt_repo.update(prompt_id, {"active": False})
    return ApiMessage(status="ok", message="Prompt deactivated")
