"""
Celery indexing tasks.
"""
from __future__ import annotations

import asyncio
from typing import Any

from app.core.celery_app import celery_app
from celery.utils.log import get_task_logger

task_logger = get_task_logger(__name__)


def _run_async(coro: Any) -> Any:
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(
    name="app.tasks.index_tasks.index_page",
    queue="index",
    max_retries=3,
)
def index_page_task(page_data: dict) -> dict:
    """Index a single page document into OpenSearch."""
    async def _run() -> dict:
        from app.services.indexing.index_service import IndexService
        svc = IndexService()
        doc_id = await svc.index_page(page_data)
        return {"status": "ok", "doc_id": doc_id}

    return _run_async(_run())


@celery_app.task(
    name="app.tasks.index_tasks.bulk_index_pages",
    queue="index",
)
def bulk_index_pages_task(pages: list[dict]) -> dict:
    """Bulk index multiple pages."""
    async def _run() -> dict:
        from app.services.indexing.index_service import IndexService
        svc = IndexService()
        result = await svc.bulk_index_pages(pages)
        return result

    return _run_async(_run())


@celery_app.task(
    name="app.tasks.index_tasks.reindex_all",
    queue="index",
    soft_time_limit=3600,
)
def reindex_all_task() -> dict:
    """Full reindex: read all active pages from DB and index to OpenSearch."""
    async def _run() -> dict:
        from app.core.firebase import get_firestore_context
        from app.repositories.page_repository import PageRepository
        from app.services.indexing.index_service import IndexService

        index_svc = IndexService()
        indexed = 0

        async with get_firestore_context() as session:
            repo = PageRepository(session)
            offset = 0
            batch_size = 200
            while True:
                pages = await repo.get_all(offset=offset, limit=batch_size)
                if not pages:
                    break
                page_dicts = [
                    {
                        "id": str(p.id),
                        "url": p.url,
                        "domain": p.domain,
                        "title": p.title,
                        "description": p.description,
                        "content": p.content,
                        "keywords": p.keywords,
                        "language": p.language,
                        "page_rank": p.page_rank,
                        "quality_score": p.quality_score,
                        "is_https": p.is_https,
                        "crawled_at": p.crawled_at.isoformat() if p.crawled_at else None,
                    }
                    for p in pages
                ]
                result = await index_svc.bulk_index_pages(page_dicts)
                indexed += result["indexed"]
                offset += batch_size

        task_logger.info(f"Reindex complete: {indexed} pages indexed")
        return {"status": "ok", "indexed": indexed}

    return _run_async(_run())
