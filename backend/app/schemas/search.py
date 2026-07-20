"""
Search request, response, and result Pydantic schemas.
Covers web, image, video, news, and AI answer search types.
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class SearchType(str, Enum):
    WEB = "web"
    IMAGE = "image"
    VIDEO = "video"
    NEWS = "news"
    PDF = "pdf"
    ALL = "all"


class SortBy(str, Enum):
    RELEVANCE = "relevance"
    DATE = "date"
    POPULARITY = "popularity"


class SafeSearch(str, Enum):
    OFF = "off"
    MODERATE = "moderate"
    STRICT = "strict"


class DateRange(str, Enum):
    ANY = "any"
    PAST_HOUR = "hour"
    PAST_DAY = "day"
    PAST_WEEK = "week"
    PAST_MONTH = "month"
    PAST_YEAR = "year"


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------
class SearchRequest(BaseModel):
    q: str = Field(..., min_length=1, max_length=1024, description="Search query")
    type: SearchType = SearchType.WEB
    page: int = Field(default=1, ge=1, le=100)
    per_page: int = Field(default=10, ge=1, le=50)
    language: str | None = Field(default=None, max_length=10)
    region: str | None = Field(default=None, max_length=10)
    safe_search: SafeSearch = SafeSearch.MODERATE
    sort_by: SortBy = SortBy.RELEVANCE
    date_range: DateRange = DateRange.ANY
    domain: str | None = None          # Filter to specific domain
    file_type: str | None = None       # Filter by file type
    site: str | None = None            # site: operator
    exclude_site: str | None = None    # -site: operator
    include_ai_answer: bool = True     # Include AI-generated answer
    include_suggestions: bool = True

    @field_validator("q")
    @classmethod
    def strip_query(cls, v: str) -> str:
        return v.strip()


# ---------------------------------------------------------------------------
# Individual result
# ---------------------------------------------------------------------------
class SearchResult(BaseModel):
    id: str
    url: str
    title: str | None
    description: str | None
    domain: str
    content_type: str = "web"
    published_at: datetime | None = None
    crawled_at: datetime | None = None
    language: str | None = None
    score: float = 0.0
    rank: int = 0
    is_https: bool = False
    author: str | None = None
    thumbnail_url: str | None = None
    tags: list[str] = Field(default_factory=list)
    highlight: dict[str, list[str]] = Field(default_factory=dict)
    cached_url: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class AIAnswer(BaseModel):
    answer: str
    confidence: float = Field(ge=0.0, le=1.0)
    sources: list[dict[str, str]] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    generated_at: datetime


class FacetValue(BaseModel):
    value: str
    count: int


class Facets(BaseModel):
    domains: list[FacetValue] = Field(default_factory=list)
    languages: list[FacetValue] = Field(default_factory=list)
    content_types: list[FacetValue] = Field(default_factory=list)
    date_ranges: list[FacetValue] = Field(default_factory=list)
    tags: list[FacetValue] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Response
# ---------------------------------------------------------------------------
class SearchResponse(BaseModel):
    query: str
    search_type: str
    total_results: int
    page: int
    per_page: int
    total_pages: int
    results: list[SearchResult]
    ai_answer: AIAnswer | None = None
    facets: Facets = Field(default_factory=Facets)
    related_searches: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    spell_correction: str | None = None
    response_time_ms: int = 0
    is_cached: bool = False


class AutocompleteResponse(BaseModel):
    query: str
    suggestions: list[str]
    trending: list[str] = Field(default_factory=list)


class TrendingResponse(BaseModel):
    period: str
    queries: list[dict[str, Any]]


class SearchHistoryItem(BaseModel):
    id: str
    query: str
    search_type: str
    results_count: int
    created_at: datetime

    model_config = {"from_attributes": True}
