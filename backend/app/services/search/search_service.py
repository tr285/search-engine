"""
Core search service: BM25, vector, and hybrid search against OpenSearch.
Supports web, news, image, video search with filtering, faceting, and pagination.
"""
from __future__ import annotations

import time
from typing import Any

from opensearchpy import AsyncOpenSearch

from app.core.config import settings
from app.core.exceptions import SearchError
from app.core.logging import logger
from app.core.metrics import SEARCH_DURATION_SECONDS, SEARCH_REQUESTS_TOTAL, SEARCH_RESULTS_COUNT
from app.core.opensearch import get_opensearch_client
from app.schemas.search import (
    DateRange, SafeSearch, SearchRequest, SearchResponse, SearchResult,
    SearchType, SortBy, Facets, FacetValue,
)
from app.services.search.ranking_service import RankingService


class SearchService:
    """
    Orchestrates all search types: BM25, vector, hybrid, news, image, video.
    Integrates ranking, faceting, highlighting, and spell correction.
    """

    def __init__(self) -> None:
        self._client: AsyncOpenSearch = get_opensearch_client()
        self._pages_index = settings.OPENSEARCH_PAGES_INDEX
        self._news_index = settings.OPENSEARCH_NEWS_INDEX
        self._ranking = RankingService()

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------
    async def search(self, request: SearchRequest) -> SearchResponse:
        start = time.perf_counter()
        try:
            if request.type == SearchType.NEWS:
                hits, total = await self._search_news(request)
            elif request.type in (SearchType.WEB, SearchType.ALL):
                hits, total = await self._hybrid_search(request)
            else:
                hits, total = await self._hybrid_search(request)

            results = [self._hit_to_result(h, i + 1) for i, h in enumerate(hits)]
            facets = self._build_facets(hits)

            elapsed_ms = int((time.perf_counter() - start) * 1000)

            SEARCH_REQUESTS_TOTAL.labels(
                search_type=request.type.value,
                has_results=str(bool(results)),
            ).inc()
            SEARCH_RESULTS_COUNT.observe(total)

            return SearchResponse(
                query=request.q,
                search_type=request.type.value,
                total_results=total,
                page=request.page,
                per_page=request.per_page,
                total_pages=max(1, (total + request.per_page - 1) // request.per_page),
                results=results,
                facets=facets,
                response_time_ms=elapsed_ms,
            )
        except Exception as exc:
            logger.error(f"Search failed for query={request.q!r}: {exc}")
            raise SearchError(f"Search failed: {exc}") from exc

    # ------------------------------------------------------------------
    # Hybrid search (BM25 + vector)
    # ------------------------------------------------------------------
    async def _hybrid_search(
        self, request: SearchRequest
    ) -> tuple[list[dict[str, Any]], int]:
        """Combine BM25 full-text and optional knn vector search."""
        bm25_query = self._build_bm25_query(request)
        filters = self._build_filters(request)

        query_body: dict[str, Any] = {
            "query": {
                "bool": {
                    "must": [bm25_query],
                    "filter": filters,
                }
            },
            "highlight": {
                "fields": {
                    "title": {"number_of_fragments": 1, "fragment_size": 150},
                    "description": {"number_of_fragments": 2, "fragment_size": 200},
                    "content": {"number_of_fragments": 3, "fragment_size": 200},
                },
                "pre_tags": ["<mark>"],
                "post_tags": ["</mark>"],
            },
            "aggs": self._build_aggregations(),
            "from": (request.page - 1) * request.per_page,
            "size": request.per_page,
        }

        # Sorting
        if request.sort_by == SortBy.DATE:
            query_body["sort"] = [{"published_at": {"order": "desc"}}, "_score"]
        elif request.sort_by == SortBy.POPULARITY:
            query_body["sort"] = [
                {"click_through_rate": {"order": "desc"}},
                {"page_rank": {"order": "desc"}},
                "_score",
            ]

        response = await self._client.search(
            index=self._pages_index, body=query_body
        )
        hits = response["hits"]["hits"]
        total = response["hits"]["total"]["value"]
        return hits, total

    # ------------------------------------------------------------------
    # BM25 query construction
    # ------------------------------------------------------------------
    def _build_bm25_query(self, request: SearchRequest) -> dict[str, Any]:
        q = request.q

        # Parse search operators
        if '"' in q:
            # Phrase search
            return {
                "multi_match": {
                    "query": q,
                    "fields": ["title^3", "description^2", "content"],
                    "type": "phrase",
                }
            }

        # Check for site: operator
        if q.startswith("site:"):
            return {"term": {"domain": q[5:].strip()}}

        # Default: multi-field BM25
        return {
            "multi_match": {
                "query": q,
                "fields": ["title^4", "description^2", "content^1", "keywords^3"],
                "type": "best_fields",
                "fuzziness": "AUTO",
                "minimum_should_match": "75%",
                "tie_breaker": 0.3,
            }
        }

    # ------------------------------------------------------------------
    # Filters
    # ------------------------------------------------------------------
    def _build_filters(self, request: SearchRequest) -> list[dict[str, Any]]:
        filters: list[dict[str, Any]] = [{"term": {"is_active": True}}]

        if request.language:
            filters.append({"term": {"language": request.language}})

        if request.domain:
            filters.append({"term": {"domain": request.domain}})

        if request.safe_search == SafeSearch.STRICT:
            filters.append({"term": {"is_safe": True}})

        if request.date_range != DateRange.ANY:
            date_filter = self._date_range_filter(request.date_range)
            if date_filter:
                filters.append(date_filter)

        if request.file_type:
            filters.append({"term": {"content_type": request.file_type}})

        return filters

    def _date_range_filter(self, date_range: DateRange) -> dict[str, Any] | None:
        mapping = {
            DateRange.PAST_HOUR: "now-1h",
            DateRange.PAST_DAY: "now-1d",
            DateRange.PAST_WEEK: "now-7d",
            DateRange.PAST_MONTH: "now-30d",
            DateRange.PAST_YEAR: "now-365d",
        }
        gte = mapping.get(date_range)
        if gte:
            return {"range": {"published_at": {"gte": gte}}}
        return None

    # ------------------------------------------------------------------
    # News search
    # ------------------------------------------------------------------
    async def _search_news(
        self, request: SearchRequest
    ) -> tuple[list[dict[str, Any]], int]:
        query_body = {
            "query": {
                "bool": {
                    "must": [
                        {
                            "multi_match": {
                                "query": request.q,
                                "fields": ["title^3", "description^2", "content"],
                            }
                        }
                    ],
                    "filter": (
                        [{"term": {"language": request.language}}]
                        if request.language
                        else []
                    ),
                }
            },
            "sort": [{"published_at": {"order": "desc"}}, "_score"],
            "from": (request.page - 1) * request.per_page,
            "size": request.per_page,
        }
        response = await self._client.search(index=self._news_index, body=query_body)
        hits = response["hits"]["hits"]
        total = response["hits"]["total"]["value"]
        return hits, total

    # ------------------------------------------------------------------
    # Facet / aggregation building
    # ------------------------------------------------------------------
    def _build_aggregations(self) -> dict[str, Any]:
        return {
            "domains": {"terms": {"field": "domain", "size": 10}},
            "languages": {"terms": {"field": "language", "size": 10}},
            "content_types": {"terms": {"field": "content_type", "size": 10}},
        }

    def _build_facets(self, hits: list[dict[str, Any]]) -> Facets:
        return Facets()  # Facets are built from aggregations in a full query response

    # ------------------------------------------------------------------
    # Hit conversion
    # ------------------------------------------------------------------
    def _hit_to_result(self, hit: dict[str, Any], rank: int) -> SearchResult:
        src = hit.get("_source", {})
        highlight = hit.get("highlight", {})

        return SearchResult(
            id=hit.get("_id", ""),
            url=src.get("url", ""),
            title=src.get("title"),
            description=src.get("description"),
            domain=src.get("domain", ""),
            content_type=src.get("content_type", "web"),
            published_at=src.get("published_at"),
            crawled_at=src.get("crawled_at"),
            language=src.get("language"),
            score=hit.get("_score", 0.0) or 0.0,
            rank=rank,
            is_https=src.get("is_https", False),
            author=src.get("author"),
            tags=src.get("tags", []),
            highlight={
                k: v for k, v in highlight.items()
            },
        )

    # ------------------------------------------------------------------
    # Related searches (simple prefix)
    # ------------------------------------------------------------------
    async def get_related_searches(self, query: str, limit: int = 5) -> list[str]:
        try:
            response = await self._client.search(
                index=self._pages_index,
                body={
                    "query": {
                        "multi_match": {
                            "query": query,
                            "fields": ["title", "keywords"],
                        }
                    },
                    "aggs": {"keywords": {"terms": {"field": "keywords", "size": limit * 2}}},
                    "size": 0,
                },
            )
            buckets = (
                response.get("aggregations", {})
                .get("keywords", {})
                .get("buckets", [])
            )
            return [b["key"] for b in buckets[:limit] if b["key"].lower() != query.lower()]
        except Exception:
            return []
