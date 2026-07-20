"""
Page, Image, Video, PDF, and Document schemas.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class PageRead(BaseModel):
    id: uuid.UUID
    url: str
    canonical_url: str | None
    domain: str
    title: str | None
    description: str | None
    keywords: list[str]
    language: str | None
    author: str | None
    published_at: datetime | None
    word_count: int
    page_rank: float
    quality_score: float
    is_https: bool
    is_mobile_friendly: bool
    is_indexed: bool
    crawled_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PageUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=1024)
    description: str | None = None
    quality_score: float | None = Field(default=None, ge=0.0, le=1.0)
    is_active: bool | None = None


class PageSummary(BaseModel):
    id: uuid.UUID
    url: str
    title: str | None
    domain: str
    is_indexed: bool
    crawled_at: datetime | None

    model_config = {"from_attributes": True}


class ImageRead(BaseModel):
    id: uuid.UUID
    url: str
    alt_text: str | None
    title: str | None
    width: int | None
    height: int | None
    domain: str
    created_at: datetime

    model_config = {"from_attributes": True}


class VideoRead(BaseModel):
    id: uuid.UUID
    url: str
    title: str | None
    description: str | None
    thumbnail_url: str | None
    duration_seconds: int | None
    author: str | None
    domain: str
    published_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PDFRead(BaseModel):
    id: uuid.UUID
    url: str
    title: str | None
    page_count: int | None
    author: str | None
    file_size_bytes: int | None
    language: str | None
    domain: str
    created_at: datetime

    model_config = {"from_attributes": True}
