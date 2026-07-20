"""
Custom exception hierarchy and FastAPI exception handlers.
"""
from __future__ import annotations

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse


# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------
class SearchEngineError(Exception):
    """Base class for all application exceptions."""
    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"
    message: str = "An unexpected error occurred."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.message
        super().__init__(self.message)


# ---------------------------------------------------------------------------
# Authentication & Authorization
# ---------------------------------------------------------------------------
class AuthenticationError(SearchEngineError):
    status_code = 401
    error_code = "AUTHENTICATION_ERROR"
    message = "Invalid credentials."


class AuthorizationError(SearchEngineError):
    status_code = 403
    error_code = "AUTHORIZATION_ERROR"
    message = "You don't have permission to perform this action."


class InvalidTokenError(SearchEngineError):
    status_code = 401
    error_code = "INVALID_TOKEN"
    message = "Invalid or expired token."


class UserNotFoundError(SearchEngineError):
    status_code = 404
    error_code = "USER_NOT_FOUND"
    message = "User not found."


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
class SearchError(SearchEngineError):
    status_code = 503
    error_code = "SEARCH_ERROR"
    message = "Search service unavailable."


class IndexError(SearchEngineError):
    status_code = 503
    error_code = "INDEX_ERROR"
    message = "Indexing service unavailable."


class EmbeddingError(SearchEngineError):
    status_code = 503
    error_code = "EMBEDDING_ERROR"
    message = "Embedding service unavailable."


# ---------------------------------------------------------------------------
# Crawler
# ---------------------------------------------------------------------------
class CrawlError(SearchEngineError):
    status_code = 503
    error_code = "CRAWL_ERROR"
    message = "Crawl operation failed."


class RobotsDisallowedError(SearchEngineError):
    status_code = 403
    error_code = "ROBOTS_DISALLOWED"
    message = "URL is disallowed by robots.txt."


class BlockedDomainError(SearchEngineError):
    status_code = 403
    error_code = "BLOCKED_DOMAIN"
    message = "Domain is blocked."


# ---------------------------------------------------------------------------
# AI
# ---------------------------------------------------------------------------
class AIServiceError(SearchEngineError):
    status_code = 503
    error_code = "AI_SERVICE_ERROR"
    message = "AI service unavailable."


# ---------------------------------------------------------------------------
# Rate limit
# ---------------------------------------------------------------------------
class RateLimitError(SearchEngineError):
    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"
    message = "Too many requests. Please slow down."


# ---------------------------------------------------------------------------
# Resource
# ---------------------------------------------------------------------------
class NotFoundError(SearchEngineError):
    status_code = 404
    error_code = "NOT_FOUND"
    message = "Resource not found."


class ValidationError(SearchEngineError):
    status_code = 422
    error_code = "VALIDATION_ERROR"
    message = "Validation failed."


class ConflictError(SearchEngineError):
    status_code = 409
    error_code = "CONFLICT"
    message = "Resource already exists."


# ---------------------------------------------------------------------------
# FastAPI exception handlers
# ---------------------------------------------------------------------------
def _error_response(status_code: int, error_code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": error_code, "message": message, "status_code": status_code},
    )


async def search_engine_exception_handler(
    request: Request, exc: SearchEngineError
) -> JSONResponse:
    return _error_response(exc.status_code, exc.error_code, exc.message)


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return _error_response(exc.status_code, "HTTP_ERROR", str(exc.detail))


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    from app.core.logging import logger
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return _error_response(500, "INTERNAL_ERROR", "An unexpected error occurred.")
