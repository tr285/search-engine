"""
Celery worker entry point.
Start with: celery -A app.workers.worker worker --loglevel=info -Q crawl,index,embedding,analytics,cleanup,default
"""
from app.core.celery_app import celery_app

# Import all task modules to ensure they are registered
import app.tasks.crawl_tasks  # noqa: F401
import app.tasks.index_tasks  # noqa: F401
import app.tasks.embedding_tasks  # noqa: F401
import app.tasks.analytics_tasks  # noqa: F401

__all__ = ["celery_app"]
