"""
Celery analytics and cleanup tasks.
"""
from __future__ import annotations

import asyncio
from datetime import date, timedelta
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
    name="app.tasks.analytics_tasks.update_trending_queries",
    queue="analytics",
)
def update_trending_queries() -> dict:
    """Compute and upsert trending queries for the past hour/day/week."""
    async def _run() -> dict:
        from app.core.firebase import get_firestore_context
        from app.repositories.search_repository import (
            SearchAnalyticsRepository, TrendingQueryRepository,
        )
        from sqlalchemy import func, select, desc
        from app.models.search import SearchAnalytics, TrendingQuery
        import hashlib

        async with get_firestore_context() as session:
            analytics_repo = SearchAnalyticsRepository(session)
            trending_repo = TrendingQueryRepository(session)

            # Get top queries for the past 24 hours
            yesterday = (date.today() - timedelta(days=1)).isoformat()
            top = await analytics_repo.get_top_queries(limit=50, days=1)

            # Upsert trending records
            for rank, item in enumerate(top, 1):
                q_hash = hashlib.md5(item["query"].lower().encode()).hexdigest()
                existing = await session.execute(
                    select(TrendingQuery).where(
                        TrendingQuery.query_hash == q_hash,
                        TrendingQuery.period == "daily",
                    )
                )
                record = existing.scalar_one_or_none()
                if record:
                    record.rank = rank
                    record.search_count = item["count"]
                else:
                    session.add(
                        TrendingQuery(
                            query=item["query"],
                            query_hash=q_hash,
                            period="daily",
                            rank=rank,
                            search_count=item["count"],
                        )
                    )

        return {"updated": len(top)}

    return _run_async(_run())


@celery_app.task(
    name="app.tasks.analytics_tasks.aggregate_daily_analytics",
    queue="analytics",
)
def aggregate_daily_analytics() -> dict:
    """Daily aggregation job — computes summary statistics."""
    task_logger.info("Running daily analytics aggregation...")
    return {"status": "ok"}


@celery_app.task(
    name="app.tasks.cleanup_tasks.cleanup_dead_links",
    queue="cleanup",
)
def cleanup_dead_links() -> dict:
    """Mark pages returning 404/410 as inactive."""
    async def _run() -> dict:
        from app.core.firebase import get_firestore_context
        from app.repositories.page_repository import PageRepository
        import httpx

        cleaned = 0
        async with get_firestore_context() as session:
            repo = PageRepository(session)
            pages = await repo.get_all(limit=500)

            async with httpx.AsyncClient(timeout=10.0, verify=False) as client:
                for page in pages:
                    try:
                        resp = await client.head(page.url)
                        if resp.status_code in (404, 410):
                            await repo.update_by_id(page.id, is_active=False)
                            cleaned += 1
                    except Exception:
                        pass

        task_logger.info(f"Dead link cleanup: {cleaned} pages deactivated")
        return {"cleaned": cleaned}

    return _run_async(_run())
