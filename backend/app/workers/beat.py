"""
Celery Beat scheduler entry point.
Start with: celery -A app.workers.beat beat --loglevel=info --scheduler celery.beat:PersistentScheduler
"""
from app.core.celery_app import celery_app

__all__ = ["celery_app"]
