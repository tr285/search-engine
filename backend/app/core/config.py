"""
Application configuration using Pydantic v2 Settings.
All settings are loaded from environment variables / .env file.
"""
from __future__ import annotations

import os
from typing import Any

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # -------------------------------------------------------
    # App
    # -------------------------------------------------------
    APP_NAME: str = "AI Search Engine"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = Field(default="development", pattern=r"^(development|staging|production)$")
    API_PREFIX: str = "/api"
    SECRET_KEY: str = Field(
        default="dev-only-secret-key-change-in-production-32c",
        min_length=32,
    )
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"

    # -------------------------------------------------------
    # Database (Firebase)
    # -------------------------------------------------------
    FIREBASE_CREDENTIALS_PATH: str = "firebase-credentials.json"

    # -------------------------------------------------------
    # Redis
    # -------------------------------------------------------
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_MAX_CONNECTIONS: int = 50

    # -------------------------------------------------------
    # RabbitMQ / Celery
    # -------------------------------------------------------
    RABBITMQ_URL: str = "amqp://guest:guest@localhost:5672/"
    CELERY_BROKER_URL: str = ""
    CELERY_RESULT_BACKEND: str = ""

    @model_validator(mode="after")
    def set_celery_urls(self) -> "Settings":
        if not self.CELERY_BROKER_URL:
            self.CELERY_BROKER_URL = self.RABBITMQ_URL
        if not self.CELERY_RESULT_BACKEND:
            self.CELERY_RESULT_BACKEND = self.REDIS_URL
        return self

    # -------------------------------------------------------
    # OpenSearch
    # -------------------------------------------------------
    OPENSEARCH_URL: str = "http://localhost:9200"
    OPENSEARCH_USERNAME: str | None = None
    OPENSEARCH_PASSWORD: str | None = None
    OPENSEARCH_VERIFY_SSL: bool = False
    OPENSEARCH_PAGES_INDEX: str = "search_pages"
    OPENSEARCH_NEWS_INDEX: str = "search_news"
    OPENSEARCH_SUGGEST_INDEX: str = "search_suggest"

    # -------------------------------------------------------
    # Security / JWT
    # -------------------------------------------------------
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # -------------------------------------------------------
    # CORS
    # -------------------------------------------------------
    CORS_ORIGINS: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:5173"]
    )

    # -------------------------------------------------------
    # AI / LLM
    # -------------------------------------------------------
    AI_PROVIDER: str = "openai"
    OPENAI_API_KEY: str | None = None
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_MAX_TOKENS: int = 1024
    OPENAI_TEMPERATURE: float = 0.2

    # -------------------------------------------------------
    # Crawler
    # -------------------------------------------------------
    CRAWLER_USER_AGENT: str = (
        "SearchEngine/1.0 (+https://searchengine.io/bot; compatible with Googlebot)"
    )
    CRAWLER_CONCURRENCY: int = 10
    CRAWLER_DELAY_SECONDS: float = 1.0
    CRAWLER_TIMEOUT_SECONDS: int = 30
    CRAWLER_RESPECT_ROBOTS: bool = True
    CRAWLER_ENABLE_JS: bool = False
    PLAYWRIGHT_BROWSER: str = "chromium"
    PROXY_ENABLED: bool = False
    PROXY_LIST: list[str] = Field(default_factory=list)

    # -------------------------------------------------------
    # Rate Limiting
    # -------------------------------------------------------
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # -------------------------------------------------------
    # Monitoring
    # -------------------------------------------------------
    PROMETHEUS_ENABLED: bool = True
    OTEL_ENABLED: bool = False
    OTEL_ENDPOINT: str = "http://localhost:4317"

    # -------------------------------------------------------
    # Computed properties
    # -------------------------------------------------------
    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == "development"


settings = Settings()  # type: ignore[call-arg]