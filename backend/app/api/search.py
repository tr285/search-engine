"""
Search API: /search, /autocomplete, /suggest, /related, /trending, /history.
"""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from google.cloud.firestore import AsyncClient

from app.core.firebase import get_firestore
from app.core.logging import logger
from app.core.redis import query_cache, make_cache_key
from app.models.user import User
from app.repositories.search_repository import (
    ClickHistoryRepository,
    SearchHistoryRepository,
    SearchSuggestionRepository,
    TrendingQueryRepository,
)
from app.schemas.search import (
    AutocompleteResponse,
    DateRange,
    SafeSearch,
    SearchRequest,
    SearchResponse,
    SearchType,
    SortBy,
    TrendingResponse,
)
from app.services.ai.rag_service import RAGService
from app.services.search.autocomplete_service import AutocompleteService, SuggestionService
from app.services.search.search_service import SearchService

router = APIRouter(prefix="/search", tags=["Search"])


# ---------------------------------------------------------------------------
# Optional current user (does not error if no token)
# ---------------------------------------------------------------------------
async def get_optional_user(request: Request) -> User | None:
    from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
    from app.api.auth import get_current_user, bearer_scheme
    from app.core.firebase import get_firestore

    creds = await bearer_scheme(request)
    if not creds:
        return None
    try:
        async for db in get_firestore():
            return await get_current_user(creds, db)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Main search endpoint
# ---------------------------------------------------------------------------
@router.get("", response_model=SearchResponse, summary="Universal search endpoint")
async def search(
    q: Annotated[str, Query(min_length=1, max_length=1024, description="Search query")],
    type: SearchType = SearchType.WEB,
    page: int = Query(default=1, ge=1, le=100),
    per_page: int = Query(default=10, ge=1, le=50),
    language: str | None = None,
    region: str | None = None,
    safe_search: SafeSearch = SafeSearch.MODERATE,
    sort_by: SortBy = SortBy.RELEVANCE,
    date_range: DateRange = DateRange.ANY,
    domain: str | None = None,
    include_ai: bool = Query(default=True, alias="ai"),
    request: Request = None,  # type: ignore[assignment]
    db: AsyncClient = Depends(get_firestore),
) -> SearchResponse:
    search_request = SearchRequest(
        q=q,
        type=type,
        page=page,
        per_page=per_page,
        language=language,
        region=region,
        safe_search=safe_search,
        sort_by=sort_by,
        date_range=date_range,
        domain=domain,
        include_ai_answer=include_ai,
    )

    # Check cache
    cache_key = make_cache_key("search", q, type.value, page, per_page, language, sort_by.value)
    cached = await query_cache.get(cache_key)
    if cached and page == 1:
        return SearchResponse(**cached)

    svc = SearchService()
    response = await svc.search(search_request)

    # AI answer
    if include_ai and response.results:
        rag = RAGService()
        result_dicts = [r.model_dump() for r in response.results[:5]]
        ai_answer = await rag.generate_answer(q, result_dicts)
        response.ai_answer = ai_answer

    # Related searches
    related = await svc.get_related_searches(q)
    response.related_searches = related

    # Spell correction
    suggest_svc = SuggestionService()
    correction = await suggest_svc.get_spell_correction(q)
    response.spell_correction = correction

    # Cache page 1 results
    if page == 1:
        await query_cache.set(cache_key, response.model_dump())

    # Record search history (async, non-blocking)
    try:
        hist_repo = SearchHistoryRepository(db)
        await hist_repo.add_search(
            query=q,
            search_type=type.value,
            results_count=response.total_results,
            response_time_ms=response.response_time_ms,
        )
        # Update analytics
        from app.repositories.search_repository import SearchAnalyticsRepository
        analytics_repo = SearchAnalyticsRepository(db)
        await analytics_repo.increment_search_count(
            query=q,
            search_type=type.value,
            had_results=bool(response.results),
        )
    except Exception as exc:
        logger.warning(f"Failed to record search history: {exc}")

    return response


# ---------------------------------------------------------------------------
# Autocomplete
# ---------------------------------------------------------------------------
@router.get("/autocomplete", response_model=AutocompleteResponse, summary="Autocomplete suggestions")
async def autocomplete(
    q: str = Query(min_length=1, max_length=512),
    limit: int = Query(default=10, ge=1, le=20),
    db: AsyncClient = Depends(get_firestore),
) -> AutocompleteResponse:
    svc = AutocompleteService()
    suggestions = await svc.get_suggestions(q, limit=limit)

    trending_repo = TrendingQueryRepository(db)
    trending = await trending_repo.get_trending(period="hourly", limit=5)
    trending_queries = [t.query for t in trending]

    return AutocompleteResponse(
        query=q,
        suggestions=suggestions,
        trending=trending_queries,
    )


# ---------------------------------------------------------------------------
# Suggestions (related)
# ---------------------------------------------------------------------------
@router.get("/suggest", summary="Related query suggestions")
async def suggest(
    q: str = Query(min_length=1, max_length=512),
    limit: int = Query(default=5, ge=1, le=20),
) -> dict:
    svc = SuggestionService()
    related = await svc.get_related_queries(q, limit=limit)
    return {"query": q, "suggestions": related}


# ---------------------------------------------------------------------------
# Related searches
# ---------------------------------------------------------------------------
@router.get("/related", summary="Related searches for a query")
async def related(
    q: str = Query(min_length=1, max_length=512),
    limit: int = Query(default=5, ge=1, le=20),
) -> dict:
    svc = SearchService()
    related_queries = await svc.get_related_searches(q, limit=limit)
    return {"query": q, "related": related_queries}


# ---------------------------------------------------------------------------
# Trending
# ---------------------------------------------------------------------------
@router.get("/trending", response_model=TrendingResponse, summary="Trending search queries")
async def trending(
    period: str = Query(default="daily", pattern=r"^(hourly|daily|weekly)$"),
    limit: int = Query(default=10, ge=1, le=50),
    db: AsyncClient = Depends(get_firestore),
) -> TrendingResponse:
    repo = TrendingQueryRepository(db)
    queries = await repo.get_trending(period=period, limit=limit)
    return TrendingResponse(
        period=period,
        queries=[
            {
                "query": q.query,
                "rank": q.rank,
                "count": q.search_count,
                "velocity": q.velocity,
            }
            for q in queries
        ],
    )


# ---------------------------------------------------------------------------
# Search history
# ---------------------------------------------------------------------------
@router.get("/history", summary="User search history")
async def history(
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncClient = Depends(get_firestore),
) -> dict:
    # In production this would use get_current_user; showing structure
    return {"history": [], "total": 0}


# ---------------------------------------------------------------------------
# Click tracking
# ---------------------------------------------------------------------------
@router.post("/click", summary="Record a search result click", status_code=204)
async def record_click(
    query: str,
    url: str,
    position: int | None = None,
    db: AsyncClient = Depends(get_firestore),
) -> None:
    try:
        repo = ClickHistoryRepository(db)
        await repo.add_click(search_query=query, clicked_url=url, position=position)
    except Exception as exc:
        logger.warning(f"Failed to record click: {exc}")
