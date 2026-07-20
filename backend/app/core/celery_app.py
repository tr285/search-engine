"""
Celery application factory.
Configures queues, task routing, serialisation, and Beat schedule.
"""
from __future__ import annotations

from celery import Celery
from kombu import Exchange, Queue

from app.core.config import settings

DEFAULT_EXCHANGE = Exchange("default", type="direct")
CRAWL_EXCHANGE = Exchange("crawl", type="direct")
INDEX_EXCHANGE = Exchange("index", type="direct")
EMBEDDING_EXCHANGE = Exchange("embedding", type="direct")
ANALYTICS_EXCHANGE = Exchange("analytics", type="direct")
CLEANUP_EXCHANGE = Exchange("cleanup", type="direct")


def create_celery_app() -> Celery:
    app = Celery("search_engine")

    app.conf.update(
        broker_url=settings.CELERY_BROKER_URL,
        result_backend=settings.CELERY_RESULT_BACKEND,
        # Serialisation
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        # Timezone
        timezone="UTC",
        enable_utc=True,
        # Worker
        worker_prefetch_multiplier=1,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_max_tasks_per_child=500,
        # Results
        result_expires=3600,
        task_track_started=True,
        # Queues
        task_queues=[
            Queue("default", DEFAULT_EXCHANGE, routing_key="default"),
            Queue("crawl", CRAWL_EXCHANGE, routing_key="crawl"),
            Queue("index", INDEX_EXCHANGE, routing_key="index"),
            Queue("embedding", EMBEDDING_EXCHANGE, routing_key="embedding"),
            Queue("analytics", ANALYTICS_EXCHANGE, routing_key="analytics"),
            Queue("cleanup", CLEANUP_EXCHANGE, routing_key="cleanup"),
        ],
        task_default_queue="default",
        task_default_exchange="default",
        task_default_routing_key="default",
        # Task routing
        task_routes={
            "app.tasks.crawl_tasks.*": {"queue": "crawl"},
            "app.tasks.index_tasks.*": {"queue": "index"},
            "app.tasks.embedding_tasks.*": {"queue": "embedding"},
            "app.tasks.analytics_tasks.*": {"queue": "analytics"},
            "app.tasks.cleanup_tasks.*": {"queue": "cleanup"},
        },
        # Beat schedule (periodic tasks)
        beat_schedule={
            "process-crawl-queue-every-30s": {
                "task": "app.tasks.crawl_tasks.process_crawl_queue",
                "schedule": 30.0,
            },
            "update-trending-queries-hourly": {
                "task": "app.tasks.analytics_tasks.update_trending_queries",
                "schedule": 3600.0,
            },
            "generate-pending-embeddings-every-5m": {
                "task": "app.tasks.embedding_tasks.generate_pending_embeddings",
                "schedule": 300.0,
            },
            "cleanup-dead-links-daily": {
                "task": "app.tasks.cleanup_tasks.cleanup_dead_links",
                "schedule": 86400.0,
            },
            "aggregate-daily-analytics": {
                "task": "app.tasks.analytics_tasks.aggregate_daily_analytics",
                "schedule": 86400.0,
            },
        },
    )
    return app


celery_app = create_celery_app()
