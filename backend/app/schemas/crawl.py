"""
Crawl request and response schemas.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class CrawlURLRequest(BaseModel):
    url: str = Field(..., description="URL to crawl")
    depth: int = Field(default=0, ge=0, le=10)
    force: bool = Field(default=False, description="Force recrawl even if recently crawled")
    enable_js: bool = Field(default=False, description="Use Playwright for JS rendering")
    priority: int = Field(default=5, ge=1, le=10)


class CrawlDomainRequest(BaseModel):
    domain: str = Field(..., description="Domain to crawl (e.g. example.com)")
    start_url: str | None = None
    max_depth: int = Field(default=3, ge=0, le=10)
    max_pages: int = Field(default=500, ge=1, le=10000)
    respect_robots: bool = True
    crawl_delay: float = Field(default=1.0, ge=0.0, le=60.0)
    enable_js: bool = False
    priority: int = Field(default=5, ge=1, le=10)


class CrawlJobRead(BaseModel):
    id: uuid.UUID
    domain_name: str
    status: str
    start_url: str
    max_depth: int
    max_pages: int
    pages_crawled: int
    pages_indexed: int
    pages_failed: int
    pages_skipped: int
    started_at: datetime | None
    completed_at: datetime | None
    error: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CrawlQueueItemRead(BaseModel):
    id: uuid.UUID
    url: str
    domain: str
    depth: int
    priority: int
    status: str
    attempts: int
    created_at: datetime

    model_config = {"from_attributes": True}


class CrawlStatusResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    progress: float = Field(ge=0.0, le=100.0)
    pages_crawled: int
    pages_indexed: int
    pages_failed: int
    eta_seconds: int | None = None
    message: str | None = None
