"""
Page, Image, Video, PDF, and Document database models.
These are the core content types indexed by the search engine.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from typing import Optional
from pydantic import BaseModel, Field

class Base(BaseModel):
    pass
from app.models.base import TimestampMixin, UUIDMixin


class Page(Base, UUIDMixin, TimestampMixin):
    """A crawled web page — the core content unit."""



    # Identity
    url: str

    canonical_url: str | None

    domain: str

    url_hash: str


    # Content
    title: str | None

    description: str | None
    keywords: list[str]
    content: str | None
    content_hash: str | None

    word_count: int
    language: str | None

    charset: str | None


    # Metadata
    author: str | None

    published_at: datetime | None

    modified_at: datetime | None

    content_type: str


    # Structure
    headings: list[str]
    internal_links: list[str]
    external_links: list[str]
    inbound_link_count: int
    outbound_link_count: int

    # Rich metadata
    structured_data: dict
    open_graph: dict
    twitter_card: dict
    breadcrumbs: list

    # Ranking signals
    page_rank: float
    quality_score: float
    freshness_score: float
    spam_score: float
    click_through_rate: float

    # Technical signals
    is_https: bool
    is_mobile_friendly: bool
    response_time_ms: int | None
    http_status: int | None
    page_size_bytes: int | None

    # Status
    is_indexed: bool
    is_active: bool
    is_duplicate: bool
    crawled_at: datetime | None

    next_crawl_at: datetime | None

    crawl_depth: int

    # Embedding status
    has_embedding: bool

    # Relationships
    images: Optional[list["Image"]] = None
    ranking_signals: Optional[list["RankingSignal"]] = None

    def __repr__(self) -> str:
        return f"<Page id={self.id} url={self.url[:80]!r}>"


class Image(Base, UUIDMixin, TimestampMixin):
    """Image associated with a crawled page."""

    
    page_id: uuid.UUID | None
    url: str

    alt_text: str | None

    title: str | None

    width: int | None
    height: int | None
    file_size_bytes: int | None
    mime_type: str | None

    domain: str

    is_indexed: bool

    # Relationships
    page: Optional["Page"] = None

    def __repr__(self) -> str:
        return f"<Image id={self.id} url={self.url[:60]!r}>"


class Video(Base, UUIDMixin, TimestampMixin):
    """Video content discovered during crawling."""

    
    url: str

    page_url: str | None

    title: str | None

    description: str | None
    thumbnail_url: str | None

    duration_seconds: int | None
    author: str | None

    domain: str

    embed_url: str | None

    published_at: datetime | None

    is_indexed: bool

    def __repr__(self) -> str:
        return f"<Video id={self.id} title={self.title!r}>"


class PDF(Base, UUIDMixin, TimestampMixin):
    """PDF document indexed by the search engine."""

    
    url: str

    title: str | None

    content: str | None
    page_count: int | None
    author: str | None

    creator: str | None

    file_size_bytes: int | None
    language: str | None

    domain: str

    published_at: datetime | None

    is_indexed: bool
    has_embedding: bool

    def __repr__(self) -> str:
        return f"<PDF id={self.id} title={self.title!r}>"


class Document(Base, UUIDMixin, TimestampMixin):
    """Generic document (DOCX, XLSX, PPTX, etc.)."""

    
    url: str

    title: str | None

    content: str | None
    file_type: str | None

    file_size_bytes: int | None
    author: str | None

    domain: str

    language: str | None

    is_indexed: bool

    def __repr__(self) -> str:
        return f"<Document id={self.id} type={self.file_type!r} url={self.url[:60]!r}>"