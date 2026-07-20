"""app/api/__init__.py — collect all routers."""
from fastapi import APIRouter

from app.api.auth import router as auth_router
from app.api.search import router as search_router
from app.api.crawl import router as crawl_router
from app.api.index import router as index_router
from app.api.pages import router as pages_router
from app.api.admin import router as admin_router
from app.api.users import router as users_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(search_router)
api_router.include_router(crawl_router)
api_router.include_router(index_router)
api_router.include_router(pages_router)
api_router.include_router(admin_router)
api_router.include_router(users_router)

__all__ = ["api_router"]
