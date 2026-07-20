"""
News article database model.
"""
from __future__ import annotations

from datetime import datetime


from typing import Optional
from pydantic import BaseModel, Field

class Base(BaseModel):
    pass
from app.models.base import TimestampMixin, UUIDMixin


class News(Base, UUIDMixin, TimestampMixin):
    """News article crawled from news sources."""


    url: str

    url_hash: str

    title: str

    description: str | None
    content: str | None
    author: str | None

    source_name: str | None

    source_url: str | None

    domain: str

    image_url: str | None

    language: str | None

    tags: list[str]
    categories: list[str]
    published_at: datetime | None

    sentiment_score: float | None
    quality_score: float
    is_indexed: bool
    view_count: int

    def __repr__(self) -> str:
        return f"<News id={self.id} title={self.title[:60]!r}>"
