"""
Page, Image, Video, PDF, and Document repositories.
"""
from __future__ import annotations

from app.models.page import Page, Image, Video, PDF, Document
from google.cloud import firestore
import hashlib
import uuid
from datetime import datetime, timezone

from app.repositories.base import BaseRepository


def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()


class PageRepository(BaseRepository[Page]):
    model = Page
    collection_name = "pages"

    async def get_by_url(self, url: str) -> Page | None:
        return await self.get_by_field("url_hash", url_hash(url))

    async def get_by_domain(
        self, domain: str, *, page: int = 1, per_page: int = 20
    ) -> tuple[list[Page], int]:
        offset = (page - 1) * per_page
        query = self.collection.where(filter="domain", op_string="==", value=domain)
        # Note: accurate counting requires aggregations in Firestore.
        total_query = query.count()
        results_count = await total_query.get()
        total = results_count[0][0].value if results_count else 0
        
        query = query.order_by("crawled_at", direction=firestore.Query.DESCENDING)
        if offset > 0:
            query = query.offset(offset)
        query = query.limit(per_page)
        
        results = []
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                results.append(self.model(**data))
        return results, total

    async def get_unindexed(self, limit: int = 100) -> list[Page]:
        query = self.collection.where(filter="is_indexed", op_string="==", value=False)
        query = query.where(filter="is_active", op_string="==", value=True)
        query = query.order_by("quality_score", direction=firestore.Query.DESCENDING).limit(limit)
        
        results = []
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                results.append(self.model(**data))
        return results

    async def get_without_embedding(self, limit: int = 100) -> list[Page]:
        query = self.collection.where(filter="has_embedding", op_string="==", value=False)
        query = query.where(filter="is_active", op_string="==", value=True).limit(limit)
        
        results = []
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                results.append(self.model(**data))
        return results

    async def get_by_content_hash(self, content_hash: str) -> Page | None:
        return await self.get_by_field("content_hash", content_hash)

    async def mark_indexed(self, page_id: str | uuid.UUID) -> None:
        await self.update_by_id(page_id, is_indexed=True)

    async def mark_embedding_done(self, page_id: str | uuid.UUID) -> None:
        await self.update_by_id(page_id, has_embedding=True)

    async def upsert(self, url: str, **kwargs: object) -> tuple[Page, bool]:
        """Create or update a page. Returns (page, created)."""
        url_h = url_hash(url)
        existing = await self.get_by_field("url_hash", url_h)
        if existing:
            kwargs["updated_at"] = datetime.now(tz=timezone.utc).isoformat()
            updated_page = await self.update_by_id(existing.id, **kwargs)
            if updated_page:
                return updated_page, False
            return existing, False
            
        kwargs["url_hash"] = url_h
        page = await self.create(url=url, **kwargs)
        return page, True

    async def increment_inbound_links(self, url: str) -> None:
        url_h = url_hash(url)
        existing = await self.get_by_field("url_hash", url_h)
        if existing:
            await self.update_by_id(existing.id, inbound_link_count=firestore.Increment(1))

    async def get_pages_with_consecutive_failures(
        self,
        min_failures: int = 5,
        last_attempt_before: datetime | None = None,
    ) -> list[Page]:
        query = self.collection.where(filter="crawl_failures", op_string=">=", value=min_failures)
        if last_attempt_before:
            query = query.where(filter="last_crawled_at", op_string="<", value=last_attempt_before.isoformat())
            
        query = query.limit(500)
        results = []
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                results.append(self.model(**data))
        return results

    async def mark_inactive(self, page_id: object) -> None:
        await self.update_by_id(str(page_id), is_active=False)

    async def count(self, condition: object = None) -> int:
        return await super().count()


class ImageRepository(BaseRepository[Image]):
    model = Image
    collection_name = "images"

    async def get_by_page(self, page_id: str | uuid.UUID) -> list[Image]:
        return await self.get_many_by_field("page_id", str(page_id))


class VideoRepository(BaseRepository[Video]):
    model = Video
    collection_name = "videos"

    async def get_by_url(self, url: str) -> Video | None:
        return await self.get_by_field("url", url)


class PDFRepository(BaseRepository[PDF]):
    model = PDF
    collection_name = "pdfs"

    async def get_unindexed(self, limit: int = 50) -> list[PDF]:
        query = self.collection.where(filter="is_indexed", op_string="==", value=False).limit(limit)
        results = []
        async for doc in query.stream():
            data = doc.to_dict()
            if data:
                results.append(self.model(**data))
        return results
