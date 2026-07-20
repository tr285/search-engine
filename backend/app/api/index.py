"""
Index API: trigger indexing, reindex, delete documents.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from google.cloud.firestore import AsyncClient

from app.api.auth import get_current_superuser
from app.core.firebase import get_firestore
from app.models.user import User
from app.services.indexing.index_service import IndexService

router = APIRouter(prefix="/index", tags=["Indexing"])


@router.post("", status_code=202, summary="Index a document immediately")
async def index_document(
    document: dict,
    current_user: User = Depends(get_current_superuser),
) -> dict:
    svc = IndexService()
    doc_id = await svc.index_page(document)
    return {"status": "indexed", "doc_id": doc_id}


@router.post("/reindex", status_code=202, summary="Trigger full reindex job")
async def reindex(
    current_user: User = Depends(get_current_superuser),
) -> dict:
    from app.tasks.index_tasks import reindex_all_task
    task = reindex_all_task.delay()
    return {"status": "queued", "task_id": task.id}


@router.delete("/{doc_id}", status_code=204, summary="Delete a document from the index")
async def delete_document(
    doc_id: str,
    current_user: User = Depends(get_current_superuser),
) -> None:
    svc = IndexService()
    await svc.delete_page(doc_id)


@router.get("/stats", summary="Index statistics")
async def index_stats(
    current_user: User = Depends(get_current_superuser),
) -> dict:
    from app.core.config import settings
    svc = IndexService()
    pages_count = await svc.get_document_count(settings.OPENSEARCH_PAGES_INDEX)
    news_count = await svc.get_document_count(settings.OPENSEARCH_NEWS_INDEX)
    return {
        "pages": pages_count,
        "news": news_count,
    }
