"""
Search-related models: SearchHistory, ClickHistory, SearchAnalytics,
TrendingQuery, SearchSuggestion.
"""
from __future__ import annotations

import uuid
from datetime import datetime


from typing import Optional
from pydantic import BaseModel, Field

class Base(BaseModel):
    pass
from app.models.base import TimestampMixin, UUIDMixin


class SearchHistory(Base, UUIDMixin, TimestampMixin):
    """User search history record."""

    
    user_id: uuid.UUID | None
    session_id: str | None

    query: str

    search_type: str

    results_count: int
    response_time_ms: int | None
    filters: dict
    ip_address: str | None

    user_agent: str | None

    language: str | None

    safe_search: bool

    def __repr__(self) -> str:
        return f"<SearchHistory id={self.id} query={self.query[:40]!r}>"


class ClickHistory(Base, UUIDMixin, TimestampMixin):
    """User click on a search result."""

    
    user_id: uuid.UUID | None
    session_id: str | None

    search_query: str

    clicked_url: str

    clicked_position: int | None
    dwell_time_seconds: int | None
    search_type: str


    def __repr__(self) -> str:
        return f"<ClickHistory query={self.search_query[:30]!r} url={self.clicked_url[:40]!r}>"


class SearchAnalytics(Base, UUIDMixin, TimestampMixin):
    """Aggregated search analytics by query and date."""



    query: str

    query_hash: str

    date_bucket: str

    search_count: int
    click_count: int
    avg_response_time_ms: float
    avg_results_count: float
    zero_results_count: int
    search_type: str


    def __repr__(self) -> str:
        return f"<SearchAnalytics query={self.query[:30]!r} date={self.date_bucket!r}>"


class TrendingQuery(Base, UUIDMixin, TimestampMixin):
    """Trending search query at a point in time."""



    query: str

    query_hash: str

    period: str

    rank: int
    search_count: int
    velocity: float
    category: str | None


    def __repr__(self) -> str:
        return f"<TrendingQuery rank={self.rank} query={self.query[:40]!r} period={self.period!r}>"


class SearchSuggestion(Base, UUIDMixin, TimestampMixin):
    """Curated or computed search suggestions."""


    query: str

    query_hash: str

    weight: int
    suggestion_type: str

    category: str | None

    is_active: bool

    def __repr__(self) -> str:
        return f"<SearchSuggestion query={self.query!r} weight={self.weight}>"
