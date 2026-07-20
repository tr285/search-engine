"""
Analytics and admin Pydantic schemas.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AnalyticsSummary(BaseModel):
    total_searches: int
    total_clicks: int
    avg_response_time_ms: float
    zero_results_rate: float
    top_queries: list[dict[str, Any]]
    top_domains: list[dict[str, Any]]
    searches_by_type: dict[str, int]
    period: str


class TrendingQueryRead(BaseModel):
    query: str
    rank: int
    search_count: int
    velocity: float
    period: str
    category: str | None

    model_config = {"from_attributes": True}


class DomainStats(BaseModel):
    hostname: str
    page_count: int
    indexed_page_count: int
    domain_authority: float
    last_crawled_at: datetime | None


class HealthResponse(BaseModel):
    status: str  # healthy | degraded | unhealthy
    version: str
    environment: str
    timestamp: datetime
    services: dict[str, dict[str, Any]]


class StatsResponse(BaseModel):
    total_pages: int
    total_indexed_pages: int
    total_domains: int
    total_users: int
    total_searches_today: int
    index_size_documents: int
    crawl_queue_size: int
    active_crawl_jobs: int


class MetricsResponse(BaseModel):
    """Prometheus metrics text format (returned as plain text)."""
    content_type: str = "text/plain; version=0.0.4"


class LogsRequest(BaseModel):
    level: str = Field(default="INFO", pattern=r"^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")
    limit: int = Field(default=100, ge=1, le=1000)
    since: datetime | None = None
