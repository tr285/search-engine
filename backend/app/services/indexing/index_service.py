"""
OpenSearch indexing service.
Handles bulk indexing, incremental updates, real-time indexing, and document deletion.
"""
from __future__ import annotations

import hashlib
from typing import Any

from opensearchpy import helpers as opensearch_helpers
from opensearchpy import AsyncOpenSearch

from app.core.config import settings
from app.core.exceptions import IndexError
from app.core.logging import logger
from app.core.metrics import INDEX_DOCUMENTS_TOTAL, INDEX_ERRORS_TOTAL, INDEX_SIZE_DOCUMENTS
from app.core.opensearch import get_opensearch_client


class IndexService:
    """
    Full-featured OpenSearch indexing service.
    Supports bulk, incremental, and real-time indexing with version tracking.
    """

    def __init__(self) -> None:
        self._client: AsyncOpenSearch = get_opensearch_client()
        self._pages_index = settings.OPENSEARCH_PAGES_INDEX
        self._news_index = settings.OPENSEARCH_NEWS_INDEX

    # ------------------------------------------------------------------
    # Page indexing
    # ------------------------------------------------------------------
    async def index_page(self, page_data: dict[str, Any]) -> str:
        """Index a single page document. Returns the document ID."""
        doc_id = page_data.get("id") or hashlib.sha256(
            page_data["url"].encode()
        ).hexdigest()[:16]

        try:
            await self._client.index(
                index=self._pages_index,
                id=str(doc_id),
                body=self._prepare_page_doc(page_data),
            )
            INDEX_DOCUMENTS_TOTAL.labels(index_name="pages", operation="index").inc()
            logger.debug(f"Indexed page: {page_data.get('url', doc_id)}")
            return str(doc_id)
        except Exception as exc:
            INDEX_ERRORS_TOTAL.labels(index_name="pages").inc()
            logger.error(f"Failed to index page {doc_id}: {exc}")
            raise IndexError(f"Page indexing failed: {exc}") from exc

    async def bulk_index_pages(
        self, pages: list[dict[str, Any]], *, chunk_size: int = 200
    ) -> dict[str, int]:
        """Bulk index multiple pages. Returns success/failure counts."""
        if not pages:
            return {"indexed": 0, "failed": 0}

        actions = [
            {
                "_index": self._pages_index,
                "_id": page.get("id") or hashlib.sha256(
                    page["url"].encode()
                ).hexdigest()[:16],
                "_source": self._prepare_page_doc(page),
            }
            for page in pages
        ]

        try:
            success, failed_items = await opensearch_helpers.async_bulk(
                self._client,
                actions,
                chunk_size=chunk_size,
                raise_on_error=False,
                return_errors=True,
            )
            failed = len(failed_items)
            INDEX_DOCUMENTS_TOTAL.labels(index_name="pages", operation="bulk").inc(success)
            if failed:
                INDEX_ERRORS_TOTAL.labels(index_name="pages").inc(failed)
                logger.warning(f"Bulk index: {failed} pages failed")
            return {"indexed": success, "failed": failed}
        except Exception as exc:
            INDEX_ERRORS_TOTAL.labels(index_name="pages").inc()
            raise IndexError(f"Bulk indexing failed: {exc}") from exc

    async def update_page(self, doc_id: str, update_fields: dict[str, Any]) -> None:
        """Partial update an indexed page document."""
        try:
            await self._client.update(
                index=self._pages_index,
                id=doc_id,
                body={"doc": update_fields},
            )
        except Exception as exc:
            raise IndexError(f"Page update failed: {exc}") from exc

    async def delete_page(self, doc_id: str) -> None:
        """Remove a page from the index."""
        try:
            await self._client.delete(
                index=self._pages_index, id=doc_id, ignore=[404]
            )
            INDEX_DOCUMENTS_TOTAL.labels(index_name="pages", operation="delete").inc()
        except Exception as exc:
            raise IndexError(f"Page deletion failed: {exc}") from exc

    async def update_page_embedding(
        self, doc_id: str, embedding: list[float]
    ) -> None:
        """Update the knn_vector embedding field for a page."""
        await self.update_page(doc_id, {"embedding": embedding})

    # ------------------------------------------------------------------
    # News indexing
    # ------------------------------------------------------------------
    async def index_news(self, news_data: dict[str, Any]) -> str:
        doc_id = news_data.get("id") or hashlib.sha256(
            news_data["url"].encode()
        ).hexdigest()[:16]
        try:
            await self._client.index(
                index=self._news_index,
                id=str(doc_id),
                body=news_data,
            )
            INDEX_DOCUMENTS_TOTAL.labels(index_name="news", operation="index").inc()
            return str(doc_id)
        except Exception as exc:
            raise IndexError(f"News indexing failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Suggest index
    # ------------------------------------------------------------------
    async def index_suggestion(self, query: str, weight: int = 100) -> None:
        """Add a completion suggestion to the suggest index."""
        doc_id = hashlib.md5(query.lower().encode()).hexdigest()
        try:
            await self._client.index(
                index=settings.OPENSEARCH_SUGGEST_INDEX,
                id=doc_id,
                body={
                    "suggest": {"input": [query], "weight": weight},
                    "query": query,
                    "weight": weight,
                },
            )
        except Exception as exc:
            logger.warning(f"Suggestion indexing failed: {exc}")

    # ------------------------------------------------------------------
    # Reindex
    # ------------------------------------------------------------------
    async def reindex(self, source_index: str, dest_index: str) -> dict[str, Any]:
        """Reindex from source to destination index."""
        try:
            result = await self._client.reindex(
                body={
                    "source": {"index": source_index},
                    "dest": {"index": dest_index},
                },
                wait_for_completion=False,
            )
            return result
        except Exception as exc:
            raise IndexError(f"Reindex failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------
    async def get_document_count(self, index: str) -> int:
        try:
            result = await self._client.count(index=index)
            count = result.get("count", 0)
            INDEX_SIZE_DOCUMENTS.labels(index_name=index).set(count)
            return count
        except Exception:
            return 0

    # ------------------------------------------------------------------
    # Document preparation
    # ------------------------------------------------------------------
    def _prepare_page_doc(self, page: dict[str, Any]) -> dict[str, Any]:
        """Normalise page fields for OpenSearch mapping."""
        return {
            "url": page.get("url", ""),
            "canonical_url": page.get("canonical_url"),
            "domain": page.get("domain", ""),
            "title": page.get("title", ""),
            "description": page.get("description", ""),
            "content": (page.get("content") or "")[:50000],
            "headings": page.get("headings", []),
            "keywords": page.get("keywords", []),
            "language": page.get("language"),
            "content_type": page.get("content_type", "text/html"),
            "page_rank": page.get("page_rank", 0.0),
            "quality_score": page.get("quality_score", 0.0),
            "freshness_score": page.get("freshness_score", 0.0),
            "click_through_rate": page.get("click_through_rate", 0.0),
            "is_https": page.get("is_https", False),
            "is_mobile_friendly": page.get("is_mobile_friendly", False),
            "word_count": page.get("word_count", 0),
            "published_at": page.get("published_at"),
            "crawled_at": page.get("crawled_at"),
            "updated_at": page.get("updated_at"),
            "author": page.get("author"),
            "tags": page.get("tags", []),
            "inbound_links": page.get("inbound_link_count", 0),
            "outbound_links": page.get("outbound_link_count", 0),
        }
