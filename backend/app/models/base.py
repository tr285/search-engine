"""
Base model mixins: UUID primary key and auto-managed timestamps.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from typing import Optional
from pydantic import BaseModel, Field

class UUIDMixin(BaseModel):
    """UUID primary key mixin."""
    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class TimestampMixin(BaseModel):
    """Automatic created_at and updated_at timestamps."""
    created_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))


class SoftDeleteMixin(BaseModel):
    """Soft delete support via deleted_at timestamp."""
    deleted_at: datetime | None = None

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
