"""
Firebase (Firestore) database initialization and dependency injection.
"""
from __future__ import annotations

import os
from typing import Any

import firebase_admin
from firebase_admin import credentials, firestore
from google.cloud.firestore import AsyncClient

from app.core.config import settings
from app.core.logging import logger

_db: AsyncClient | None = None

def init_firebase() -> None:
    """Initialize Firebase Admin SDK."""
    global _db
    try:
        if not firebase_admin._apps:
            # For local dev, look for the credentials file
            # In production GCP, default credentials are used if this is omitted.
            cred_path = settings.FIREBASE_CREDENTIALS_PATH
            if os.path.exists(cred_path):
                cred = credentials.Certificate(cred_path)
                firebase_admin.initialize_app(cred)
                logger.info("Firebase initialized using credentials file.")
            else:
                logger.warning(f"Firebase credentials not found at {cred_path}. Using Application Default Credentials.")
                firebase_admin.initialize_app()
        
        # We use the async client for Firestore
        _db = firestore.AsyncClient()
        logger.info("Firestore AsyncClient created.")
    except Exception as e:
        logger.error(f"Failed to initialize Firebase: {e}")
        raise

def get_firestore() -> AsyncClient:
    """Dependency injection for Firestore client."""
    global _db
    if _db is None:
        init_firebase()
    return _db

async def check_db_connection() -> bool:
    """Test the Firestore connection."""
    try:
        db = get_firestore()
        # Simple read to test connection (e.g., getting a non-existent document or collections list)
        collections = await db.collections()
        async for _ in collections:
            break
        return True
    except Exception as exc:
        logger.warning(f"Firestore health check failed: {exc}")
        return False
