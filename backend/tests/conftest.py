"""
Shared test fixtures and configuration.
"""
from __future__ import annotations

import asyncio
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import AsyncClient, ASGITransport

from app.core.config import settings
from app.models import *  # noqa: F401,F403 — ensure all models are registered
from unittest import mock

@pytest_asyncio.fixture(scope="session")
def event_loop():
    """Shared event loop for the test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_test_db():
    yield


@pytest_asyncio.fixture
async def db_session():
    # Return a mocked db session or None since we don't use SQL anymore
    yield mock.MagicMock()


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP client."""
    from main import app

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


@pytest_asyncio.fixture
async def test_user():
    from app.core.security import hash_password
    from app.models.user import User
    import uuid
    
    return User(
        id=uuid.uuid4(),
        email="test@example.com",
        username="testuser",
        hashed_password=hash_password("TestPass1!"),
        is_active=True,
        is_verified=False,
        is_superuser=False,
        last_login_at=None,
    )


@pytest_asyncio.fixture
async def auth_headers(client: AsyncClient, test_user) -> dict[str, str]:
    # In a real environment we'd insert the user, but since we mock, we just generate a token
    from app.core.security import create_access_token
    token = create_access_token({"sub": str(test_user.id)})
    return {"Authorization": f"Bearer {token}"}
