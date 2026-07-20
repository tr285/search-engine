"""
Crawl infrastructure repositories: CrawlQueue, CrawlJob, Domain, RobotsCache.
"""
from __future__ import annotations

from app.models.crawl import CrawlQueue, CrawlJob, RobotsCache, Domain, BlockedDomain
from google.cloud import firestore
import hashlib
import uuid
from datetime import datetime, timezone

from app.repositories.base import BaseRepository


def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()


class CrawlQueueRepository(BaseRepository[CrawlQueue]):
    model = CrawlQueue
    collection_name = "crawl_queue"

    async def get_pending(self, limit: int = 50) -> list[CrawlQueue]:
        query = self.collection.where(filter="status", op_string="==", value="pending")
        query = query.order_by("priority", direction=firestore.Query.DESCENDING)
        query = query.order_by("created_at", direction=firestore.Query.ASCENDING).limit(limit)
        
        results = []
        async for doc in query.stream():
            data = doc.to_dict()
            if data and data.get("attempts", 0) < data.get("max_attempts", 3):
                results.append(self.model(**data))
        return results

    async def enqueue(
        self,
        url: str,
        domain: str,
        depth: int = 0,
        priority: int = 5,
        parent_url: str | None = None,
    ) -> tuple[CrawlQueue, bool]:
        """Add URL to queue. Returns (item, created). Skips if already exists."""
        url_h = url_hash(url)
        existing = await self.get_by_field("url_hash", url_h)
        if existing:
            return existing, False
            
        item = await self.create(
            id=uuid.uuid4(),
            url=url,
            url_hash=url_h,
            domain=domain,
            depth=depth,
            priority=priority,
            parent_url=parent_url,
            status="pending",
            attempts=0,
            max_attempts=3,
        )
        return item, True

    async def mark_processing(self, item_id: uuid.UUID | str) -> None:
        await self.update_by_id(
            item_id, 
            status="processing", 
            started_at=datetime.now(tz=timezone.utc).isoformat(),
            attempts=firestore.Increment(1)
        )

    async def mark_done(self, item_id: uuid.UUID | str) -> None:
        await self.update_by_id(
            item_id, 
            status="done", 
            completed_at=datetime.now(tz=timezone.utc).isoformat()
        )

    async def mark_failed(self, item_id: uuid.UUID | str, error: str) -> None:
        await self.update_by_id(
            item_id, 
            status="failed", 
            error=error
        )

    async def queue_size(self) -> int:
        query = self.collection.where(filter="status", op_string="==", value="pending")
        count_query = query.count()
        results = await count_query.get()
        return results[0][0].value if results else 0

    async def is_queued(self, url: str) -> bool:
        return await self.exists("url_hash", url_hash(url))

    async def reset_stale_processing(self, before: datetime) -> int:
        """Reset items stuck in 'processing' state before the given timestamp."""
        query = self.collection.where(filter="status", op_string="==", value="processing")
        query = query.where(filter="started_at", op_string="<", value=before.isoformat())
        
        batch = self.db.batch()
        reset_count = 0
        
        async for doc in query.stream():
            batch.update(doc.reference, {"status": "pending", "started_at": None})
            reset_count += 1
            if reset_count % 500 == 0:
                await batch.commit()
                batch = self.db.batch()
                
        if reset_count % 500 != 0:
            await batch.commit()
            
        return reset_count


class CrawlJobRepository(BaseRepository[CrawlJob]):
    model = CrawlJob
    collection_name = "crawl_jobs"

    async def create(
        self,
        domain_id: uuid.UUID | None = None,
        domain_name: str = "",
        status: str = "queued",
        start_url: str = "",
        max_depth: int = 3,
        max_pages: int = 1000,
        config: dict | None = None,
        **extra: object,
    ) -> CrawlJob:
        """Create a new crawl job with sensible defaults."""
        # Unpack explicitly for the pydantic model
        return await super().create(
            id=uuid.uuid4(),
            domain_id=str(domain_id) if domain_id else None,
            domain_name=domain_name,
            status=status,
            start_url=start_url,
            max_depth=max_depth,
            max_pages=max_pages,
            pages_crawled=0,
            pages_indexed=0,
            pages_failed=0,
            config=config or {},
            **extra,
        )

    async def get_active_jobs(self) -> list[CrawlJob]:
        query = self.collection.where(filter="status", op_string="in", value=["queued", "running"])
        results = []
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                results.append(self.model(**data))
        return results

    async def update_stats(self, job_id: uuid.UUID | str, **stats: object) -> None:
        await self.update_by_id(job_id, **stats)

    async def complete_job(self, job_id: uuid.UUID | str, stats: dict) -> None:
        await self.update_by_id(
            job_id,
            status="completed",
            completed_at=datetime.now(tz=timezone.utc).isoformat(),
            stats=stats,
        )

    async def fail_job(self, job_id: uuid.UUID | str, error: str) -> None:
        await self.update_by_id(
            job_id,
            status="failed",
            completed_at=datetime.now(tz=timezone.utc).isoformat(),
            error=error,
        )


class DomainRepository(BaseRepository[Domain]):
    model = Domain
    collection_name = "domains"

    async def get_by_hostname(self, hostname: str) -> Domain | None:
        return await self.get_by_field("hostname", hostname)

    async def get_or_create(self, hostname: str, scheme: str = "https") -> tuple[Domain, bool]:
        existing = await self.get_by_hostname(hostname)
        if existing:
            return existing, False
        domain = await self.create(id=uuid.uuid4(), hostname=hostname, scheme=scheme)
        return domain, True

    async def increment_page_count(self, hostname: str) -> None:
        existing = await self.get_by_hostname(hostname)
        if existing:
            await self.update_by_id(existing.id, page_count=firestore.Increment(1))


class RobotsCacheRepository(BaseRepository[RobotsCache]):
    model = RobotsCache
    collection_name = "robots_cache"

    async def get_by_domain_id(self, domain_id: uuid.UUID | str) -> RobotsCache | None:
        return await self.get_by_field("domain_id", str(domain_id))


class BlockedDomainRepository(BaseRepository[BlockedDomain]):
    model = BlockedDomain
    collection_name = "blocked_domains"

    async def is_blocked(self, hostname: str) -> bool:
        item = await self.get_by_field("hostname", hostname)
        return item is not None and item.is_active

    async def get_by_hostname(self, hostname: str) -> BlockedDomain | None:
        return await self.get_by_field("hostname", hostname)
