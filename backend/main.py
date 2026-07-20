"""
AI Search Engine — FastAPI Application Entry Point.
Production-grade async backend with full middleware stack,
OpenSearch, PostgreSQL, Redis, Celery, and AI integration.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.exceptions import (
    SearchEngineError,
    http_exception_handler,
    search_engine_exception_handler,
    unhandled_exception_handler,
)
from app.core.logging import logger
from app.core.metrics import init_app_info
from app.core.tracing import setup_tracing


# ---------------------------------------------------------------------------
# Application lifespan (startup / shutdown)
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage startup and shutdown of all external connections."""
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION} [{settings.APP_ENV}]")

    # ---- Startup ----
    # Database (Firebase)
    from app.core.firebase import check_db_connection
    if not await check_db_connection():
        logger.warning("Firebase connection failed on startup — check credentials.")
    else:
        logger.info("Firebase connected.")

    # Redis
    from app.core.redis import check_redis_connection
    if not await check_redis_connection():
        logger.warning("Redis connection failed on startup.")
    else:
        logger.info("Redis connected.")

    # OpenSearch
    from app.core.opensearch import check_opensearch_connection, setup_indices
    if await check_opensearch_connection():
        logger.info("OpenSearch connected.")
        try:
            await setup_indices()
        except Exception as exc:
            logger.warning(f"OpenSearch index setup error: {exc}")
    else:
        logger.warning("OpenSearch connection failed on startup.")

    # Prometheus app info
    init_app_info(settings.APP_VERSION, settings.APP_ENV)

    yield  # Application is running

    # ---- Shutdown ----
    logger.info("Shutting down — closing connections...")
    from app.core.redis import close_redis
    from app.core.opensearch import close_opensearch
    await close_redis()
    await close_opensearch()
    logger.info("Shutdown complete.")


# ---------------------------------------------------------------------------
# Create FastAPI application
# ---------------------------------------------------------------------------
def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Production-grade AI-powered search engine backend. "
            "Combines BM25, semantic vector search, and RAG-based AI answers."
        ),
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )

    # ----------------------------------------------------------------
    # Middleware (order matters — outermost first)
    # ----------------------------------------------------------------
    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Security headers
    from app.middleware.logging_middleware import SecurityHeadersMiddleware
    app.add_middleware(SecurityHeadersMiddleware)

    # Request logging
    from app.middleware.logging_middleware import LoggingMiddleware
    app.add_middleware(LoggingMiddleware)

    # Rate limiting
    if settings.RATE_LIMIT_ENABLED:
        from app.middleware.rate_limit import RateLimitMiddleware
        app.add_middleware(
            RateLimitMiddleware,
            max_requests=settings.RATE_LIMIT_REQUESTS,
            window_seconds=settings.RATE_LIMIT_WINDOW_SECONDS,
        )

    # ----------------------------------------------------------------
    # Exception handlers
    # ----------------------------------------------------------------
    app.add_exception_handler(SearchEngineError, search_engine_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)

    # ----------------------------------------------------------------
    # API routers
    # ----------------------------------------------------------------
    from app.api import api_router
    app.include_router(api_router, prefix=settings.API_PREFIX)

    # ----------------------------------------------------------------
    # Root / health endpoints (no prefix)
    # ----------------------------------------------------------------
    @app.get("/", tags=["Root"])
    async def root() -> dict:
        return {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "status": "running",
            "docs": "/docs",
        }

    @app.get("/health", tags=["Health"])
    async def health() -> dict:
        """Quick liveness probe — does not check downstream services."""
        return {"status": "ok", "version": settings.APP_VERSION}

    # ----------------------------------------------------------------
    # Prometheus metrics endpoint (open — secured at reverse proxy level)
    # ----------------------------------------------------------------
    if settings.PROMETHEUS_ENABLED:
        from prometheus_client import make_asgi_app
        metrics_app = make_asgi_app()
        app.mount("/metrics", metrics_app)

    # ----------------------------------------------------------------
    # OpenTelemetry
    # ----------------------------------------------------------------
    setup_tracing(app)

    return app


app = create_app()


# ---------------------------------------------------------------------------
# Development entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.is_development,
        log_level=settings.LOG_LEVEL.lower(),
        workers=1,
        loop="uvloop",
    )