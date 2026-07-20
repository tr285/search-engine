"""
Authentication API: register, login, refresh token.
Includes JWT bearer dependency for protected routes.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from google.cloud.firestore import AsyncClient

from app.core.firebase import get_firestore
from app.core.exceptions import AuthenticationError, InvalidTokenError, UserNotFoundError
from app.core.logging import logger
from app.core.metrics import AUTH_ATTEMPTS_TOTAL
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_api_key,
    verify_password,
)
from app.models.auth import AuditLog, RefreshToken
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    APIKeyCreateRequest,
    APIKeyCreateResponse,
    APIKeyResponse,
    TokenRefreshRequest,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
)
from app.schemas.user import UserRead

router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False)


# ---------------------------------------------------------------------------
# Register
# ---------------------------------------------------------------------------
@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(
    body: UserRegisterRequest,
    request: Request,
    db: AsyncClient = Depends(get_firestore),
) -> User:
    from app.core.security import hash_password

    repo = UserRepository(db)

    if await repo.email_exists(body.email):
        raise HTTPException(status_code=409, detail="Email already registered.")
    if await repo.username_exists(body.username):
        raise HTTPException(status_code=409, detail="Username already taken.")

    user = await repo.create_with_profile(
        email=body.email,
        username=body.username,
        hashed_password=hash_password(body.password),
    )

    # Audit log
    db.add(
        AuditLog(
            user_id=user.id,
            action="user.register",
            ip_address=request.client.host if request.client else None,
            created_at=datetime.now(tz=timezone.utc),
        )
    )

    AUTH_ATTEMPTS_TOTAL.labels(outcome="register_success").inc()
    logger.info(f"New user registered: {body.email}")
    return user


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------
@router.post("/login", response_model=TokenResponse, summary="Authenticate and get JWT tokens")
async def login(
    body: UserLoginRequest,
    request: Request,
    db: AsyncClient = Depends(get_firestore),
) -> TokenResponse:
    repo = UserRepository(db)
    user = await repo.get_by_email(body.email)

    if not user or not verify_password(body.password, user.hashed_password):
        AUTH_ATTEMPTS_TOTAL.labels(outcome="login_failed").inc()
        raise AuthenticationError()

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated.")

    await repo.update_last_login(user.id)

    access_token = create_access_token(str(user.id))
    refresh_token = create_refresh_token(str(user.id))

    # Persist refresh token hash
    token_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
    from datetime import timedelta
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(tz=timezone.utc)
            + timedelta(days=7),
            ip_address=request.client.host if request.client else None,
        )
    )

    AUTH_ATTEMPTS_TOTAL.labels(outcome="login_success").inc()
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=30 * 60,
    )


# ---------------------------------------------------------------------------
# Refresh
# ---------------------------------------------------------------------------
@router.post("/refresh", response_model=TokenResponse, summary="Refresh access token")
async def refresh_token(
    body: TokenRefreshRequest,
    db: AsyncClient = Depends(get_firestore),
) -> TokenResponse:
    from sqlalchemy import select

    try:
        payload = decode_token(body.refresh_token)
        if payload.get("type") != "refresh":
            raise InvalidTokenError()
        user_id = payload["sub"]
    except JWTError:
        raise InvalidTokenError()

    token_hash = hashlib.sha256(body.refresh_token.encode()).hexdigest()
    result = await db.execute(
        select(RefreshToken).where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.is_revoked == False,  # noqa: E712
        )
    )
    stored = result.scalar_one_or_none()
    
    expires_at = stored.expires_at if stored else None
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
        
    if not stored or expires_at < datetime.now(tz=timezone.utc):
        raise InvalidTokenError("Refresh token is expired or revoked.")

    new_access = create_access_token(user_id)
    new_refresh = create_refresh_token(user_id)

    # Revoke old, store new
    stored.is_revoked = True
    stored.revoked_at = datetime.now(tz=timezone.utc)
    new_hash = hashlib.sha256(new_refresh.encode()).hexdigest()
    from datetime import timedelta
    db.add(
        RefreshToken(
            user_id=stored.user_id,
            token_hash=new_hash,
            expires_at=datetime.now(tz=timezone.utc) + timedelta(days=7),
        )
    )

    return TokenResponse(
        access_token=new_access, refresh_token=new_refresh, expires_in=30 * 60
    )


# ---------------------------------------------------------------------------
# Current user dependency
# ---------------------------------------------------------------------------
async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncClient = Depends(get_firestore),
) -> User:
    """FastAPI dependency: extract and validate the JWT bearer token."""
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    try:
        payload = decode_token(credentials.credentials)
        user_id = payload.get("sub")
        if not user_id:
            raise InvalidTokenError()
    except JWTError:
        raise InvalidTokenError()

    repo = UserRepository(db)
    user = await repo.get_by_id(uuid.UUID(user_id))
    if not user or not user.is_active:
        raise UserNotFoundError()
    return user


async def get_current_superuser(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Superuser access required.")
    return current_user


# ---------------------------------------------------------------------------
# API Keys
# ---------------------------------------------------------------------------
@router.post(
    "/api-keys",
    response_model=APIKeyCreateResponse,
    status_code=201,
    summary="Create a new API key",
)
async def create_api_key(
    body: APIKeyCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncClient = Depends(get_firestore),
) -> APIKeyCreateResponse:
    from app.core.security import hash_api_key
    from app.models.auth import APIKey

    raw_key, hashed_key = generate_api_key()
    key_obj = APIKey(
        user_id=current_user.id,
        name=body.name,
        hashed_key=hashed_key,
        key_prefix=raw_key[:12],
        scopes=body.scopes,
        expires_at=body.expires_at,
    )
    db.add(key_obj)
    await db.flush()
    await db.refresh(key_obj)

    return APIKeyCreateResponse(
        id=key_obj.id,
        name=key_obj.name,
        key_prefix=key_obj.key_prefix,
        scopes=key_obj.scopes,
        is_active=key_obj.is_active,
        expires_at=key_obj.expires_at,
        created_at=key_obj.created_at,
        raw_key=raw_key,
    )
