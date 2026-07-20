"""
Celery embedding tasks.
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
    name="app.tasks.embedding_tasks.generate_page_embedding",
    queue="embedding",
    max_retries=2,
)
def generate_page_embedding(page_id: str, page_data: dict) -> dict:
    """Generate and store vector embedding for a single page."""
    async def _run() -> dict:
        from app.services.indexing.embedding_service import EmbeddingService
        from app.services.indexing.index_service import IndexService

        embedding_svc = EmbeddingService()
        index_svc = IndexService()

        embedding = await embedding_svc.embed_page(page_data)
        await index_svc.update_page_embedding(page_id, embedding)

        # Mark has_embedding in DB
        from app.core.firebase import get_firestore_context
        from app.repositories.page_repository import PageRepository
        async with get_firestore_context() as session:
            repo = PageRepository(session)
            await repo.mark_embedding_done(page_id)

        return {"status": "ok", "page_id": page_id}

    return _run_async(_run())


@celery_app.task(
    name="app.tasks.embedding_tasks.generate_pending_embeddings",
    queue="embedding",
)
def generate_pending_embeddings() -> dict:
    """Generate embeddings for all pages that don't have one yet."""
    async def _run() -> dict:
        from app.core.firebase import get_firestore_context
        from app.repositories.page_repository import PageRepository

        async with get_firestore_context() as session:
            repo = PageRepository(session)
            pages = await repo.get_without_embedding(limit=50)

        for page in pages:
            page_data = {
                "title": page.title,
                "description": page.description,
                "content": page.content,
                "url": page.url,
            }
            generate_page_embedding.delay(str(page.id), page_data)

        return {"dispatched": len(pages)}

    return _run_async(_run())
