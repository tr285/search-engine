"""
User, UserProfile, and UserPreferences database models.
"""
from __future__ import annotations

import uuid
from datetime import datetime


from pydantic import BaseModel, Field
from typing import Optional

class Base(BaseModel):
    pass
from app.models.base import TimestampMixin, UUIDMixin, SoftDeleteMixin


class User(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """Core user account."""

    
    email: str

    username: str

    hashed_password: str

    is_active: bool
    is_verified: bool
    is_superuser: bool
    last_login_at: datetime | None


    # Relationships
    profile: Optional["UserProfile"] = None
    preferences: Optional["UserPreferences"] = None
    api_keys: Optional[list["APIKey"]] = None

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r}>"


class UserProfile(Base, UUIDMixin, TimestampMixin):
    """Extended user profile information."""

    
    user_id: uuid.UUID
    full_name: str | None

    avatar_url: str | None

    bio: str | None
    location: str | None

    website: str | None

    total_searches: int
    total_clicks: int

    # Relationships
    user: Optional["User"] = None

    def __repr__(self) -> str:
        return f"<UserProfile user_id={self.user_id} name={self.full_name!r}>"


class UserPreferences(Base, UUIDMixin, TimestampMixin):
    """User search preferences and personalisation settings."""

    
    user_id: uuid.UUID
    language: str

    region: str | None

    safe_search: bool
    results_per_page: int
    default_search_type: str

    theme: str

    personalized_results: bool
    search_history_enabled: bool
    blocked_domains: list[str]
    preferred_domains: list[str]
    extra: dict

    # Relationships
    user: Optional["User"] = None

    def __repr__(self) -> str:
        return f"<UserPreferences user_id={self.user_id}>"
