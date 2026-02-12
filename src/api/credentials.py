from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.dependencies import get_credential_repo
from src.db.repositories import CredentialRepository, sanitize_credential_document
from src.models.schemas import (
    ApiMessage,
    CredentialCreate,
    CredentialListResponse,
    CredentialResponse,
    CredentialUpdate,
)

router = APIRouter(prefix="/credentials", tags=["Credentials"])


def _to_credential_response(doc: dict) -> CredentialResponse:
    safe_doc = sanitize_credential_document(doc)
    return CredentialResponse(
        id=str(safe_doc["_id"]),
        service=safe_doc["service"],
        name=safe_doc["name"],
        username_email=safe_doc.get("username_email"),
        active=safe_doc.get("active", True),
        created_at=safe_doc["created_at"],
        updated_at=safe_doc["updated_at"],
        last_used_at=safe_doc.get("last_used_at"),
    )


@router.post("", response_model=CredentialResponse, status_code=status.HTTP_201_CREATED)
async def create_credential(
    payload: CredentialCreate,
    credential_repo: CredentialRepository = Depends(get_credential_repo),
) -> CredentialResponse:
    credential_id = await credential_repo.create(payload.model_dump(mode="json"))
    created = await credential_repo.get_by_id(credential_id)
    if not created:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create credential")
    return _to_credential_response(created)


@router.get("", response_model=CredentialListResponse)
async def list_credentials(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    service: str | None = Query(default=None),
    active: bool | None = Query(default=None),
    q: str | None = Query(default=None),
    credential_repo: CredentialRepository = Depends(get_credential_repo),
) -> CredentialListResponse:
    rows, total = await credential_repo.list_all(skip=skip, limit=limit, service=service, active=active, query_text=q)
    return CredentialListResponse(
        items=[_to_credential_response(item) for item in rows],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{credential_id}", response_model=CredentialResponse)
async def get_credential(
    credential_id: str,
    credential_repo: CredentialRepository = Depends(get_credential_repo),
) -> CredentialResponse:
    doc = await credential_repo.get_by_id(credential_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found")
    return _to_credential_response(doc)


@router.patch("/{credential_id}", response_model=CredentialResponse)
async def update_credential(
    credential_id: str,
    payload: CredentialUpdate,
    credential_repo: CredentialRepository = Depends(get_credential_repo),
) -> CredentialResponse:
    current = await credential_repo.get_by_id(credential_id)
    if not current:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found")

    changes = payload.model_dump(exclude_none=True, mode="json")
    if changes:
        await credential_repo.update(credential_id, changes)

    updated = await credential_repo.get_by_id(credential_id)
    if not updated:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update credential")
    return _to_credential_response(updated)


@router.delete("/{credential_id}", response_model=ApiMessage)
async def delete_credential(
    credential_id: str,
    credential_repo: CredentialRepository = Depends(get_credential_repo),
) -> ApiMessage:
    deleted = await credential_repo.soft_delete(credential_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found")
    return ApiMessage(status="deleted", message="Credential soft deleted")


@router.post("/{credential_id}/activate", response_model=ApiMessage)
async def activate_credential(
    credential_id: str,
    credential_repo: CredentialRepository = Depends(get_credential_repo),
) -> ApiMessage:
    doc = await credential_repo.get_by_id(credential_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found")
    await credential_repo.update(credential_id, {"active": True})
    return ApiMessage(status="ok", message="Credential activated")


@router.post("/{credential_id}/deactivate", response_model=ApiMessage)
async def deactivate_credential(
    credential_id: str,
    credential_repo: CredentialRepository = Depends(get_credential_repo),
) -> ApiMessage:
    doc = await credential_repo.get_by_id(credential_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found")
    await credential_repo.update(credential_id, {"active": False})
    return ApiMessage(status="ok", message="Credential deactivated")
