"""
Crawl API: submit URL/domain crawl jobs, check status.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from google.cloud.firestore import AsyncClient

from app.api.auth import get_current_user
from app.core.firebase import get_firestore
from app.core.logging import logger
from app.models.user import User
from app.repositories.crawl_repository import (
    BlockedDomainRepository,
    CrawlJobRepository,
    CrawlQueueRepository,
    DomainRepository,
)
from app.schemas.crawl import (
    CrawlDomainRequest,
    CrawlJobRead,
    CrawlStatusResponse,
    CrawlURLRequest,
)

router = APIRouter(prefix="/crawl", tags=["Crawler"])


# ---------------------------------------------------------------------------
# Submit a single URL
# ---------------------------------------------------------------------------
@router.post("", status_code=202, summary="Submit a URL for crawling")
async def crawl_url(
    body: CrawlURLRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncClient = Depends(get_firestore),
) -> dict:
    import tldextract

    ext = tldextract.extract(body.url)
    domain = f"{ext.domain}.{ext.suffix}"

    blocked_repo = BlockedDomainRepository(db)
    if await blocked_repo.is_blocked(domain):
        raise HTTPException(status_code=403, detail=f"Domain {domain!r} is blocked.")

    queue_repo = CrawlQueueRepository(db)
    item, created = await queue_repo.enqueue(
        url=body.url,
        domain=domain,
        depth=body.depth,
        priority=body.priority,
    )

    if not created and not body.force:
        return {"status": "already_queued", "queue_id": str(item.id), "url": body.url}

    # Dispatch Celery task immediately
    from app.tasks.crawl_tasks import crawl_single_url
    crawl_single_url.delay(body.url, depth=body.depth, enable_js=body.enable_js)

    logger.info(f"URL submitted for crawl: {body.url} by user {current_user.id}")
    return {"status": "queued", "queue_id": str(item.id), "url": body.url}


# ---------------------------------------------------------------------------
# Submit a full domain crawl
# ---------------------------------------------------------------------------
@router.post("/domain", status_code=202, summary="Submit a full domain crawl job")
async def crawl_domain(
    body: CrawlDomainRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncClient = Depends(get_firestore),
) -> CrawlJobRead:
    blocked_repo = BlockedDomainRepository(db)
    if await blocked_repo.is_blocked(body.domain):
        raise HTTPException(status_code=403, detail=f"Domain {body.domain!r} is blocked.")

    domain_repo = DomainRepository(db)
    domain_obj, _ = await domain_repo.get_or_create(body.domain)

    job_repo = CrawlJobRepository(db)
    start_url = body.start_url or f"https://{body.domain}/"

    job = await job_repo.create(
        domain_id=domain_obj.id,
        domain_name=body.domain,
        status="queued",
        start_url=start_url,
        max_depth=body.max_depth,
        max_pages=body.max_pages,
        config={
            "respect_robots": body.respect_robots,
            "enable_js": body.enable_js,
            "crawl_delay": body.crawl_delay,
        },
    )

    # Dispatch background task
    from app.tasks.crawl_tasks import crawl_domain_task
    crawl_domain_task.delay(
        body.domain,
        start_url,
        max_depth=body.max_depth,
        max_pages=body.max_pages,
        job_id=str(job.id),
    )

    logger.info(f"Domain crawl job created: {body.domain} (job={job.id})")
    return CrawlJobRead.model_validate(job)


# ---------------------------------------------------------------------------
# Job status
# ---------------------------------------------------------------------------
@router.get("/status/{job_id}", response_model=CrawlStatusResponse, summary="Get crawl job status")
async def crawl_status(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncClient = Depends(get_firestore),
) -> CrawlStatusResponse:
    repo = CrawlJobRepository(db)
    job = await repo.get_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Crawl job not found.")

    progress = 0.0
    if job.max_pages > 0:
        progress = min(100.0, (job.pages_crawled / job.max_pages) * 100)

    return CrawlStatusResponse(
        job_id=job.id,
        status=job.status,
        progress=progress,
        pages_crawled=job.pages_crawled,
        pages_indexed=job.pages_indexed,
        pages_failed=job.pages_failed,
    )


# ---------------------------------------------------------------------------
# List jobs
# ---------------------------------------------------------------------------
@router.get("/jobs", response_model=list[CrawlJobRead], summary="List crawl jobs")
async def list_jobs(
    current_user: User = Depends(get_current_user),
    db: AsyncClient = Depends(get_firestore),
) -> list[CrawlJobRead]:
    repo = CrawlJobRepository(db)
    jobs = await repo.get_all(limit=50, order_by=None)
    return [CrawlJobRead.model_validate(j) for j in jobs]
