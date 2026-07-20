"""
Users API: current user profile and preferences.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from google.cloud.firestore import AsyncClient

from app.api.auth import get_current_user
from app.core.firebase import get_firestore
from app.models.user import User
from app.repositories.user_repository import UserProfileRepository, UserPreferencesRepository
from app.schemas.user import (
    UserPreferencesRead,
    UserPreferencesUpdate,
    UserProfileRead,
    UserProfileUpdate,
    UserRead,
)

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserRead, summary="Get current user")
async def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.get("/me/profile", response_model=UserProfileRead, summary="Get user profile")
async def get_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncClient = Depends(get_firestore),
) -> UserProfileRead:
    from fastapi import HTTPException
    repo = UserProfileRepository(db)
    profile = await repo.get_by_user_id(current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return UserProfileRead.model_validate(profile)


@router.put("/me/profile", response_model=UserProfileRead, summary="Update user profile")
async def update_profile(
    body: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncClient = Depends(get_firestore),
) -> UserProfileRead:
    from fastapi import HTTPException
    repo = UserProfileRepository(db)
    profile = await repo.get_by_user_id(current_user.id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")

    updates = body.model_dump(exclude_none=True)
    for key, value in updates.items():
        setattr(profile, key, value)
    await db.flush()
    await db.refresh(profile)
    return UserProfileRead.model_validate(profile)


@router.get("/me/preferences", response_model=UserPreferencesRead, summary="Get user preferences")
async def get_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncClient = Depends(get_firestore),
) -> UserPreferencesRead:
    from fastapi import HTTPException
    repo = UserPreferencesRepository(db)
    prefs = await repo.get_by_user_id(current_user.id)
    if not prefs:
        raise HTTPException(status_code=404, detail="Preferences not found.")
    return UserPreferencesRead.model_validate(prefs)


@router.put(
    "/me/preferences", response_model=UserPreferencesRead, summary="Update user preferences"
)
async def update_preferences(
    body: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncClient = Depends(get_firestore),
) -> UserPreferencesRead:
    from fastapi import HTTPException
    repo = UserPreferencesRepository(db)
    prefs = await repo.get_by_user_id(current_user.id)
    if not prefs:
        raise HTTPException(status_code=404, detail="Preferences not found.")

    updates = body.model_dump(exclude_none=True)
    for key, value in updates.items():
        setattr(prefs, key, value)
    await db.flush()
    await db.refresh(prefs)
    return UserPreferencesRead.model_validate(prefs)
