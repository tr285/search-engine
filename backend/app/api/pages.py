"""
Pages API: read, update, delete crawled pages.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from google.cloud.firestore import AsyncClient

from app.api.auth import get_current_user, get_current_superuser
from app.core.firebase import get_firestore
from app.models.user import User
from app.repositories.page_repository import PageRepository
from app.schemas.page import PageRead, PageUpdate

router = APIRouter(prefix="/pages", tags=["Pages"])


@router.get("/{page_id}", response_model=PageRead, summary="Get page details")
async def get_page(
    page_id: uuid.UUID,
    db: AsyncClient = Depends(get_firestore),
) -> PageRead:
    repo = PageRepository(db)
    page = await repo.get_by_id(page_id)
    if not page:
        raise HTTPException(status_code=404, detail="Page not found.")
    return PageRead.model_validate(page)


@router.put("/{page_id}", response_model=PageRead, summary="Update page metadata")
async def update_page(
    page_id: uuid.UUID,
    body: PageUpdate,
    current_user: User = Depends(get_current_superuser),
    db: AsyncClient = Depends(get_firestore),
) -> PageRead:
    repo = PageRepository(db)
    updates = body.model_dump(exclude_none=True)
    page = await repo.update_by_id(page_id, **updates)
    if not page:
        raise HTTPException(status_code=404, detail="Page not found.")
    return PageRead.model_validate(page)


@router.delete("/{page_id}", status_code=204, summary="Delete a page")
async def delete_page(
    page_id: uuid.UUID,
    current_user: User = Depends(get_current_superuser),
    db: AsyncClient = Depends(get_firestore),
) -> None:
    repo = PageRepository(db)
    deleted = await repo.delete_by_id(page_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Page not found.")

    # Also remove from OpenSearch
    from app.services.indexing.index_service import IndexService
    svc = IndexService()
    await svc.delete_page(str(page_id))
