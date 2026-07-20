"""
User, UserProfile, and UserPreferences repositories.
"""
from __future__ import annotations

from app.models.user import User, UserProfile, UserPreferences
from google.cloud import firestore
import uuid
from datetime import datetime, timezone

from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User
    collection_name = "users"

    async def get_by_email(self, email: str) -> User | None:
        return await self.get_by_field("email", email)

    async def get_by_username(self, username: str) -> User | None:
        return await self.get_by_field("username", username)

    async def get_with_profile(self, user_id: uuid.UUID) -> User | None:
        user = await self.get_by_id(user_id)
        if not user:
            return None
        
        # Manually fetch relations
        profile_repo = UserProfileRepository(self.db)
        prefs_repo = UserPreferencesRepository(self.db)
        
        user.profile = await profile_repo.get_by_user_id(user_id)
        user.preferences = await prefs_repo.get_by_user_id(user_id)
        
        return user

    async def update_last_login(self, user_id: uuid.UUID) -> None:
        await self.update_by_id(user_id, last_login_at=datetime.now(tz=timezone.utc).isoformat())

    async def email_exists(self, email: str) -> bool:
        return await self.exists("email", email)

    async def username_exists(self, username: str) -> bool:
        return await self.exists("username", username)

    async def create_with_profile(
        self,
        email: str,
        username: str,
        hashed_password: str,
    ) -> User:
        user = await self.create(
            id=uuid.uuid4(),
            email=email,
            username=username,
            hashed_password=hashed_password,
            is_active=True,
            is_verified=False,
            is_superuser=False,
            last_login_at=None,
        )
        
        # Create default profile and preferences
        profile_repo = UserProfileRepository(self.db)
        prefs_repo = UserPreferencesRepository(self.db)
        
        await profile_repo.create(
            user_id=str(user.id),
            total_searches=0,
            total_clicks=0,
            full_name=username,
        )
        
        await prefs_repo.create(
            user_id=str(user.id),
            language="en",
            safe_search=True,
            results_per_page=10,
            default_search_type="web",
            theme="system",
            personalized_results=True,
            search_history_enabled=True,
            blocked_domains=[],
            preferred_domains=[],
            extra={}
        )
        
        return user


class UserProfileRepository(BaseRepository[UserProfile]):
    model = UserProfile
    collection_name = "user_profiles"

    async def get_by_user_id(self, user_id: uuid.UUID | str) -> UserProfile | None:
        return await self.get_by_field("user_id", str(user_id))

    async def increment_searches(self, user_id: uuid.UUID | str) -> None:
        profile = await self.get_by_user_id(user_id)
        if profile:
            await self.update_by_id(profile.id, total_searches=firestore.Increment(1))

    async def increment_clicks(self, user_id: uuid.UUID | str) -> None:
        profile = await self.get_by_user_id(user_id)
        if profile:
            await self.update_by_id(profile.id, total_clicks=firestore.Increment(1))


class UserPreferencesRepository(BaseRepository[UserPreferences]):
    model = UserPreferences
    collection_name = "user_preferences"

    async def get_by_user_id(self, user_id: uuid.UUID | str) -> UserPreferences | None:
        return await self.get_by_field("user_id", str(user_id))
