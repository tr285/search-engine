"""
Authentication models: APIKey, RefreshToken, AuditLog.
"""
from __future__ import annotations

import uuid
from datetime import datetime


from typing import Optional
from pydantic import BaseModel, Field

class Base(BaseModel):
    pass
from app.models.base import TimestampMixin, UUIDMixin


class APIKey(Base, UUIDMixin, TimestampMixin):
    """API key for programmatic access."""

    
    user_id: uuid.UUID
    name: str

    hashed_key: str

    key_prefix: str

    is_active: bool
    expires_at: datetime | None

    last_used_at: datetime | None

    scopes: list[str]
    request_count: int

    # Relationships
    user: Optional["User"] = None  # type: ignore[name-defined]

    def __repr__(self) -> str:
        return f"<APIKey id={self.id} prefix={self.key_prefix!r} user={self.user_id}>"


class RefreshToken(Base, UUIDMixin, TimestampMixin):
    """Issued JWT refresh tokens (for revocation support)."""

    
    user_id: uuid.UUID
    token_hash: str

    expires_at: datetime

    is_revoked: bool
    revoked_at: datetime | None

    user_agent: str | None

    ip_address: str | None


    def __repr__(self) -> str:
        return f"<RefreshToken id={self.id} user={self.user_id} revoked={self.is_revoked}>"


class AuditLog(Base, UUIDMixin):
    """Security audit log for authentication and admin actions."""

    
    user_id: uuid.UUID | None
    action: str

    resource_type: str | None

    resource_id: str | None

    ip_address: str | None

    user_agent: str | None

    status: str

    details: dict
    created_at: datetime


    def __repr__(self) -> str:
        return f"<AuditLog action={self.action!r} user={self.user_id} status={self.status!r}>"
