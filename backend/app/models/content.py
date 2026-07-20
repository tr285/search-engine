"""
Content enrichment models: Tag, Category, Synonym, Embedding.
"""
from __future__ import annotations

import uuid
from datetime import datetime


from typing import Optional
from pydantic import BaseModel, Field

class Base(BaseModel):
    pass
from app.models.base import TimestampMixin, UUIDMixin


class Tag(Base, UUIDMixin, TimestampMixin):
    """Content tag used for faceted search and categorisation."""


    name: str

    slug: str

    description: str | None
    usage_count: int
    is_active: bool

    def __repr__(self) -> str:
        return f"<Tag name={self.name!r}>"


class Category(Base, UUIDMixin, TimestampMixin):
    """Hierarchical content category."""


    name: str

    slug: str

    description: str | None
    parent_id: uuid.UUID | None
    level: int
    is_active: bool

    def __repr__(self) -> str:
        return f"<Category name={self.name!r} level={self.level}>"


class Synonym(Base, UUIDMixin, TimestampMixin):
    """Query synonym pair for query expansion."""


    term: str

    synonyms: list[str]
    language: str

    is_active: bool
    source: str


    def __repr__(self) -> str:
        return f"<Synonym term={self.term!r} count={len(self.synonyms)}>"


class Embedding(Base, UUIDMixin, TimestampMixin):
    """Stored vector embedding for a content item."""



    content_id: str

    content_type: str

    model: str

    dimension: int
    # Store vector as JSON array (actual storage in OpenSearch knn_vectorreturn f"<Embedding content={self.content_type}:{self.content_id} model={self.model!r}>"
    vector_json: list
    token_count: int | None
    is_valid: bool

    def __repr__(self) -> str:
        return f"<Embedding content={self.content_type}:{self.content_id} model={self.model!r}>"
