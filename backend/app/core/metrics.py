"""
Prometheus metrics registry.
All Counters, Histograms, and Gauges are defined here to avoid duplication.
Import them from this module in any service.
"""
from __future__ import annotations

from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
    Info,
    REGISTRY,
    CollectorRegistry,
)

# ---------------------------------------------------------------------------
# Application info
# ---------------------------------------------------------------------------
APP_INFO = Info("search_engine_app", "Application metadata")


def init_app_info(version: str, environment: str) -> None:
    APP_INFO.info({"version": version, "environment": environment})


# ---------------------------------------------------------------------------
# Search metrics
# ---------------------------------------------------------------------------
SEARCH_REQUESTS_TOTAL = Counter(
    "search_requests_total",
    "Total search requests",
    ["search_type", "has_results"],
)

SEARCH_DURATION_SECONDS = Histogram(
    "search_duration_seconds",
    "Search request duration",
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
)

SEARCH_RESULTS_COUNT = Histogram(
    "search_results_count",
    "Number of results returned per search",
    buckets=[0, 1, 5, 10, 20, 50, 100, 500, 1000],
)

SEARCH_CACHE_HITS_TOTAL = Counter(
    "search_cache_hits_total",
    "Total search cache hits",
)

SEARCH_ZERO_RESULTS_TOTAL = Counter(
    "search_zero_results_total",
    "Searches that returned zero results",
    ["search_type"],
)

# ---------------------------------------------------------------------------
# AI / LLM metrics
# ---------------------------------------------------------------------------
AI_REQUESTS_TOTAL = Counter(
    "ai_requests_total",
    "Total AI/LLM API requests",
    ["operation", "model"],
)

AI_REQUEST_DURATION_SECONDS = Histogram(
    "ai_request_duration_seconds",
    "Duration of AI/LLM API calls",
    ["operation"],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0],
)

AI_TOKENS_USED_TOTAL = Counter(
    "ai_tokens_used_total",
    "Total tokens consumed by AI/LLM",
    ["operation", "model"],
)

AI_ERRORS_TOTAL = Counter(
    "ai_errors_total",
    "Total AI/LLM API errors",
    ["error_type"],
)

# ---------------------------------------------------------------------------
# Crawler metrics
# ---------------------------------------------------------------------------
CRAWL_PAGES_PROCESSED_TOTAL = Counter(
    "crawl_pages_processed_total",
    "Total pages processed by the crawler",
    ["content_type", "status_code"],
)

CRAWL_DURATION_SECONDS = Histogram(
    "crawl_duration_seconds",
    "Duration of individual page crawls",
    buckets=[0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0],
)

CRAWL_ERRORS_TOTAL = Counter(
    "crawl_errors_total",
    "Total crawler errors",
    ["error_type"],
)

CRAWL_QUEUE_SIZE = Gauge(
    "crawl_queue_size",
    "Current size of the crawl queue",
)

ACTIVE_CRAWL_JOBS = Gauge(
    "active_crawl_jobs",
    "Number of active crawl jobs",
)

# ---------------------------------------------------------------------------
# Indexing metrics
# ---------------------------------------------------------------------------
INDEX_DOCUMENTS_TOTAL = Counter(
    "index_documents_total",
    "Total documents indexed",
    ["index_name", "operation"],
)

INDEX_ERRORS_TOTAL = Counter(
    "index_errors_total",
    "Total indexing errors",
    ["index_name"],
)

INDEX_SIZE_DOCUMENTS = Gauge(
    "index_size_documents",
    "Current number of documents in index",
    ["index_name"],
)

# ---------------------------------------------------------------------------
# Authentication metrics
# ---------------------------------------------------------------------------
AUTH_ATTEMPTS_TOTAL = Counter(
    "auth_attempts_total",
    "Total authentication attempts",
    ["outcome"],
)

# ---------------------------------------------------------------------------
# HTTP request metrics
# ---------------------------------------------------------------------------
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status_code"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration",
    ["method", "endpoint"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)

# ---------------------------------------------------------------------------
# Database metrics
# ---------------------------------------------------------------------------
DB_POOL_SIZE = Gauge("db_pool_size", "Database connection pool size")
DB_POOL_CHECKED_OUT = Gauge("db_pool_checked_out", "Database connections currently in use")
DB_QUERY_DURATION_SECONDS = Histogram(
    "db_query_duration_seconds",
    "Database query duration",
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
)

# ---------------------------------------------------------------------------
# Cache metrics
# ---------------------------------------------------------------------------
CACHE_HITS_TOTAL = Counter("cache_hits_total", "Total Redis cache hits", ["namespace"])
CACHE_MISSES_TOTAL = Counter("cache_misses_total", "Total Redis cache misses", ["namespace"])
CACHE_SET_TOTAL = Counter("cache_set_total", "Total Redis cache sets", ["namespace"])
