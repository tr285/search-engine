"""
Crawler infrastructure models: CrawlQueue, CrawlJob, RobotsCache, Sitemap,
Domain, BlockedDomain.
"""
from __future__ import annotations

import uuid
from datetime import datetime


from typing import Optional
from pydantic import BaseModel, Field

class Base(BaseModel):
    pass
from app.models.base import TimestampMixin, UUIDMixin


class Domain(Base, UUIDMixin, TimestampMixin):
    """Tracked domain with crawl metadata and authority signals."""


    hostname: str

    scheme: str

    domain_authority: float
    page_count: int
    indexed_page_count: int
    last_crawled_at: datetime | None

    next_crawl_at: datetime | None

    crawl_priority: int
    is_active: bool
    is_blocked: bool
    language: str | None

    country: str | None

    description: str | None
    robots_url: str | None

    sitemap_url: str | None

    total_crawl_errors: int
    extra: dict

    # Relationships
    crawl_jobs: Optional[list["CrawlJob"]] = None
    robots_cache: Optional[list["RobotsCache"]] = None

    def __repr__(self) -> str:
        return f"<Domain id={self.id} hostname={self.hostname!r}>"


class CrawlQueue(Base, UUIDMixin, TimestampMixin):
    """URLs waiting to be crawled."""


    url: str

    url_hash: str

    domain: str

    depth: int
    priority: int
    status: str

    attempts: int
    max_attempts: int
    scheduled_at: datetime | None

    started_at: datetime | None

    completed_at: datetime | None

    error: str | None
    parent_url: str | None

    force_recrawl: bool

    def __repr__(self) -> str:
        return f"<CrawlQueue id={self.id} status={self.status!r} url={self.url[:60]!r}>"


class CrawlJob(Base, UUIDMixin, TimestampMixin):
    """A crawl job tracking a domain crawl session."""

    
    domain_id: uuid.UUID | None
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
    config: dict
    stats: dict

    # Relationships
    domain: Optional["Domain"] = None

    def __repr__(self) -> str:
        return f"<CrawlJob id={self.id} domain={self.domain_name!r} status={self.status!r}>"


class RobotsCache(Base, UUIDMixin, TimestampMixin):
    """Cached robots.txt content for domains."""


    domain_id: uuid.UUID
    robots_url: str

    content: str | None
    is_accessible: bool
    disallowed_paths: list
    allowed_paths: list
    crawl_delay: int | None
    sitemap_urls: list
    expires_at: datetime | None

    http_status: int | None

    # Relationships
    domain: Optional["Domain"] = None

    def __repr__(self) -> str:
        return f"<RobotsCache domain_id={self.domain_id}>"


class Sitemap(Base, UUIDMixin, TimestampMixin):
    """Parsed XML sitemap entry."""


    url: str

    domain: str

    is_index: bool
    parent_sitemap: str | None

    url_count: int
    last_modified: datetime | None

    last_fetched_at: datetime | None

    status: str

    error: str | None

    def __repr__(self) -> str:
        return f"<Sitemap id={self.id} url={self.url[:60]!r}>"


class BlockedDomain(Base, UUIDMixin, TimestampMixin):
    """Domains blocked from crawling and/or appearing in search results."""


    hostname: str

    reason: str | None

    block_type: str

    blocked_by: str | None

    expires_at: datetime | None

    is_active: bool

    def __repr__(self) -> str:
        return f"<BlockedDomain hostname={self.hostname!r} type={self.block_type!r}>"
