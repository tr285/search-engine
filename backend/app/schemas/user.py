"""
User-related Pydantic schemas.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class UserRead(BaseModel):
    id: uuid.UUID
    email: EmailStr
    username: str
    is_active: bool
    is_verified: bool
    is_superuser: bool
    last_login_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=100)
    email: EmailStr | None = None


class UserProfileRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str | None
    avatar_url: str | None
    bio: str | None
    location: str | None
    website: str | None
    total_searches: int
    total_clicks: int

    model_config = {"from_attributes": True}


class UserProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=255)
    bio: str | None = Field(default=None, max_length=1000)
    location: str | None = Field(default=None, max_length=255)
    website: str | None = Field(default=None, max_length=2048)
    avatar_url: str | None = None


class UserPreferencesRead(BaseModel):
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

    model_config = {"from_attributes": True}


class UserPreferencesUpdate(BaseModel):
    language: str | None = Field(default=None, max_length=10)
    region: str | None = Field(default=None, max_length=10)
    safe_search: bool | None = None
    results_per_page: int | None = Field(default=None, ge=5, le=50)
    default_search_type: str | None = None
    theme: str | None = None
    personalized_results: bool | None = None
    search_history_enabled: bool | None = None
