"""
Admin API: health, stats, metrics, system information.
All endpoints require superuser privileges.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from prometheus_client import generate_latest

from app.api.auth import get_current_superuser
from app.core.config import settings
from app.core.firebase import check_db_connection
from app.core.opensearch import check_opensearch_connection
from app.core.redis import check_redis_connection
from app.models.user import User
from app.schemas.analytics import HealthResponse, StatsResponse

router = APIRouter(prefix="/admin", tags=["Admin"])


# ---------------------------------------------------------------------------
# Health check (public — no auth required for load balancer probes)
# ---------------------------------------------------------------------------
@router.get("/health", response_model=HealthResponse, summary="System health check")
async def health() -> HealthResponse:
    db_ok = await check_db_connection()
    redis_ok = await check_redis_connection()
    opensearch_ok = await check_opensearch_connection()

    all_ok = db_ok and redis_ok and opensearch_ok
    overall_status = "healthy" if all_ok else "degraded"

    return HealthResponse(
        status=overall_status,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(tz=timezone.utc),
        services={
            "database": {"status": "healthy" if db_ok else "unhealthy"},
            "redis": {"status": "healthy" if redis_ok else "unhealthy"},
            "opensearch": {"status": "healthy" if opensearch_ok else "unhealthy"},
            "celery": {"status": "unknown"},
        },
    )


# ---------------------------------------------------------------------------
# Public minimal health (for load balancers)
# ---------------------------------------------------------------------------
@router.get("/ping", summary="Simple ping endpoint")
async def ping() -> dict:
    return {"status": "ok", "timestamp": datetime.now(tz=timezone.utc).isoformat()}


# ---------------------------------------------------------------------------
# Prometheus metrics (superuser only for sensitive metrics)
# ---------------------------------------------------------------------------
@router.get("/metrics", response_class=PlainTextResponse, summary="Prometheus metrics")
async def metrics(
    current_user: User = Depends(get_current_superuser),
) -> str:
    return generate_latest().decode("utf-8")


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------
@router.get("/stats", response_model=StatsResponse, summary="System statistics")
async def stats(
    current_user: User = Depends(get_current_superuser),
) -> StatsResponse:
    from app.core.firebase import get_firestore_context
    from app.repositories.page_repository import PageRepository
    from app.repositories.user_repository import UserRepository
    from app.repositories.crawl_repository import CrawlQueueRepository, CrawlJobRepository
    from app.repositories.search_repository import SearchAnalyticsRepository
    from app.services.indexing.index_service import IndexService

    async with get_firestore_context() as db:
        page_repo = PageRepository(db)
        user_repo = UserRepository(db)
        queue_repo = CrawlQueueRepository(db)
        job_repo = CrawlJobRepository(db)
        analytics_repo = SearchAnalyticsRepository(db)

        total_pages = await page_repo.count()
        total_indexed = await page_repo.count(
            __import__("sqlalchemy").literal(True)
        )
        total_users = await user_repo.count()
        queue_size = await queue_repo.queue_size()
        active_jobs = await job_repo.count()
        searches_today = await analytics_repo.get_total_searches_today()

    index_svc = IndexService()
    index_docs = await index_svc.get_document_count(settings.OPENSEARCH_PAGES_INDEX)

    return StatsResponse(
        total_pages=total_pages,
        total_indexed_pages=index_docs,
        total_domains=0,
        total_users=total_users,
        total_searches_today=searches_today,
        index_size_documents=index_docs,
        crawl_queue_size=queue_size,
        active_crawl_jobs=active_jobs,
    )


# ---------------------------------------------------------------------------
# Logs (tail recent log entries)
# ---------------------------------------------------------------------------
@router.get("/logs", summary="View recent application logs")
async def get_logs(
    limit: int = 100,
    current_user: User = Depends(get_current_superuser),
) -> dict:
    """Return recent log entries from the log file."""
    import os
    log_file = settings.LOG_FILE
    if not os.path.exists(log_file):
        return {"logs": [], "total": 0}
    try:
        with open(log_file) as f:
            lines = f.readlines()
        recent = lines[-limit:]
        return {"logs": recent, "total": len(lines)}
    except Exception as exc:
        return {"logs": [], "error": str(exc)}
