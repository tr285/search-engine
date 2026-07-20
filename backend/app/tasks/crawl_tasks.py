"""
Celery crawl tasks.
"""
from __future__ import annotations

import asyncio
from typing import Any

from celery import shared_task
from celery.utils.log import get_task_logger

from app.core.celery_app import celery_app
from app.core.logging import logger

task_logger = get_task_logger(__name__)


def _run_async(coro: Any) -> Any:
    """Helper to run async coroutines in Celery sync tasks."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(
    name="app.tasks.crawl_tasks.crawl_single_url",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    queue="crawl",
)
def crawl_single_url(self: Any, url: str, *, depth: int = 0, enable_js: bool = False) -> dict:
    """Crawl a single URL and index the result."""
    from app.services.crawler.crawler import AsyncCrawler
    from app.services.indexing.index_service import IndexService
    from app.core.firebase import get_firestore_context
    from app.repositories.page_repository import PageRepository
    import tldextract

    task_logger.info(f"Crawling URL: {url}")

    async def _run() -> dict:
        crawler = AsyncCrawler()
        index_svc = IndexService()
        try:
            result = await crawler.crawl_url(url, enable_js=enable_js, depth=depth)
            if not result.success:
                return {"status": "failed", "url": url, "error": result.error}

            extracted = result.extracted
            ext = tldextract.extract(url)
            domain = f"{ext.domain}.{ext.suffix}"

            async with get_firestore_context() as session:
                repo = PageRepository(session)
                page, created = await repo.upsert(
                    url=url,
                    domain=domain,
                    http_status=result.status_code,
                    response_time_ms=result.response_time_ms,
                    crawled_at=result.crawled_at,
                    crawl_depth=depth,
                    is_https=extracted.get("is_https", False),
                    **{
                        k: v for k, v in extracted.items()
                        if k in {
                            "title", "description", "keywords", "canonical_url",
                            "language", "author", "content", "word_count",
                            "content_hash", "headings", "internal_links",
                            "external_links", "structured_data", "open_graph",
                            "twitter_card",
                        }
                    },
                )

            # Index to OpenSearch
            page_dict = {
                "id": str(page.id),
                "url": url,
                "domain": domain,
                **extracted,
            }
            await index_svc.index_page(page_dict)

            await crawler.close()
            return {"status": "success", "url": url, "page_id": str(page.id)}
        except Exception as exc:
            await crawler.close()
            raise exc

    try:
        return _run_async(_run())
    except Exception as exc:
        task_logger.error(f"Crawl task failed for {url}: {exc}")
        raise self.retry(exc=exc)


@celery_app.task(
    name="app.tasks.crawl_tasks.crawl_domain",
    bind=True,
    queue="crawl",
    soft_time_limit=3600,
    time_limit=7200,
)
def crawl_domain_task(
    self: Any,
    domain: str,
    start_url: str,
    *,
    max_depth: int = 3,
    max_pages: int = 500,
    job_id: str | None = None,
) -> dict:
    """Background task to crawl an entire domain."""
    from app.services.crawler.crawler import AsyncCrawler
    from app.core.firebase import get_firestore_context
    from app.repositories.crawl_repository import CrawlJobRepository
    import uuid

    task_logger.info(f"Starting domain crawl: {domain}")

    async def _run() -> dict:
        crawler = AsyncCrawler()
        pages_crawled = 0

        async def on_page(result: Any) -> None:
            nonlocal pages_crawled
            pages_crawled += 1
            # Index each page
            crawl_single_url.delay(result.url, depth=result.extracted.get("depth", 0))

        await crawler.crawl_domain(
            start_url,
            max_depth=max_depth,
            max_pages=max_pages,
            on_page_crawled=on_page,
        )
        await crawler.close()

        if job_id:
            async with get_firestore_context() as session:
                repo = CrawlJobRepository(session)
                await repo.complete_job(
                    uuid.UUID(job_id),
                    stats={"pages_crawled": pages_crawled},
                )

        return {"status": "completed", "domain": domain, "pages_crawled": pages_crawled}

    return _run_async(_run())


@celery_app.task(
    name="app.tasks.crawl_tasks.process_crawl_queue",
    queue="crawl",
)
def process_crawl_queue() -> dict:
    """Dequeue and process pending crawl queue items."""
    async def _run() -> dict:
        from app.core.firebase import get_firestore_context
        from app.repositories.crawl_repository import CrawlQueueRepository

        async with get_firestore_context() as session:
            repo = CrawlQueueRepository(session)
            items = await repo.get_pending(limit=20)

            for item in items:
                await repo.mark_processing(item.id)
                crawl_single_url.delay(item.url, depth=item.depth)

        return {"processed": len(items)}

    return _run_async(_run())


@celery_app.task(name="app.tasks.crawl_tasks.refresh_robots_cache", queue="crawl")
def refresh_robots_cache() -> dict:
    """Refresh expired robots.txt cache entries."""
    task_logger.info("Refreshing robots.txt cache...")
    return {"status": "ok"}
