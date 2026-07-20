"""
Cleanup Celery tasks.
Handles dead links, expired sessions, old crawl queue items, and log rotation.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from app.core.celery_app import celery_app
from app.core.logging import logger


@celery_app.task(
    name="app.tasks.cleanup_tasks.cleanup_dead_links",
    bind=True,
    max_retries=2,
)
def cleanup_dead_links(self) -> dict:
    """
    Remove pages with repeated crawl failures (4xx/5xx) from active index.
    Scheduled daily.
    """
    return asyncio.run(_cleanup_dead_links_async())


async def _cleanup_dead_links_async() -> dict:
    from app.core.firebase import get_firestore_context
    from app.repositories.page_repository import PageRepository

    cutoff = datetime.now(tz=timezone.utc) - timedelta(days=30)
    removed = 0

    try:
        async with get_firestore_context() as db:
            repo = PageRepository(db)
            dead_pages = await repo.get_pages_with_consecutive_failures(
                min_failures=5,
                last_attempt_before=cutoff,
            )

            for page in dead_pages:
                await repo.mark_inactive(page.id)
                removed += 1

        logger.info(f"Dead link cleanup: deactivated {removed} pages")
        return {"status": "ok", "removed": removed}

    except Exception as exc:
        logger.error(f"Dead link cleanup failed: {exc}")
        return {"status": "error", "error": str(exc)}


@celery_app.task(
    name="app.tasks.cleanup_tasks.purge_expired_refresh_tokens",
    bind=True,
)
def purge_expired_refresh_tokens(self) -> dict:
    """Remove expired/revoked refresh tokens from the database."""
    return asyncio.run(_purge_tokens_async())


async def _purge_tokens_async() -> dict:
    from sqlalchemy import delete
    from app.core.firebase import get_firestore_context
    from app.models.auth import RefreshToken

    try:
        now = datetime.now(tz=timezone.utc)
        async with get_firestore_context() as db:
            result = await db.execute(
                delete(RefreshToken).where(
                    (RefreshToken.expires_at < now) | (RefreshToken.is_revoked == True)  # noqa: E712
                )
            )
            deleted = result.rowcount

        logger.info(f"Purged {deleted} expired/revoked refresh tokens.")
        return {"status": "ok", "deleted": deleted}

    except Exception as exc:
        logger.error(f"Token purge failed: {exc}")
        return {"status": "error", "error": str(exc)}


@celery_app.task(
    name="app.tasks.cleanup_tasks.cleanup_stale_crawl_queue",
    bind=True,
)
def cleanup_stale_crawl_queue(self) -> dict:
    """Remove crawl queue items stuck in 'processing' for more than 2 hours."""
    return asyncio.run(_cleanup_queue_async())


async def _cleanup_queue_async() -> dict:
    from app.core.firebase import get_firestore_context
    from app.repositories.crawl_repository import CrawlQueueRepository

    try:
        cutoff = datetime.now(tz=timezone.utc) - timedelta(hours=2)
        async with get_firestore_context() as db:
            repo = CrawlQueueRepository(db)
            reset_count = await repo.reset_stale_processing(before=cutoff)

        logger.info(f"Reset {reset_count} stale crawl queue items.")
        return {"status": "ok", "reset": reset_count}

    except Exception as exc:
        logger.error(f"Crawl queue cleanup failed: {exc}")
        return {"status": "error", "error": str(exc)}


@celery_app.task(
    name="app.tasks.cleanup_tasks.flush_autocomplete_cache",
    bind=True,
)
def flush_autocomplete_cache(self) -> dict:
    """Flush the Redis autocomplete cache to force refresh of suggestions."""
    return asyncio.run(_flush_cache_async())


async def _flush_cache_async() -> dict:
    from app.core.redis import autocomplete_cache

    try:
        deleted = await autocomplete_cache.flush_namespace()
        logger.info(f"Flushed autocomplete cache: {deleted} keys removed.")
        return {"status": "ok", "deleted": deleted}
    except Exception as exc:
        logger.error(f"Cache flush failed: {exc}")
        return {"status": "error", "error": str(exc)}
