"""app/repositories/__init__.py"""
from app.repositories.base import BaseRepository
from app.repositories.user_repository import UserRepository, UserProfileRepository, UserPreferencesRepository
from app.repositories.page_repository import PageRepository, ImageRepository, VideoRepository, PDFRepository
from app.repositories.crawl_repository import (
    CrawlQueueRepository, CrawlJobRepository, DomainRepository,
    RobotsCacheRepository, BlockedDomainRepository,
)
from app.repositories.search_repository import (
    SearchHistoryRepository, ClickHistoryRepository,
    SearchAnalyticsRepository, TrendingQueryRepository, SearchSuggestionRepository,
)

__all__ = [
    "BaseRepository",
    "UserRepository", "UserProfileRepository", "UserPreferencesRepository",
    "PageRepository", "ImageRepository", "VideoRepository", "PDFRepository",
    "CrawlQueueRepository", "CrawlJobRepository", "DomainRepository",
    "RobotsCacheRepository", "BlockedDomainRepository",
    "SearchHistoryRepository", "ClickHistoryRepository",
    "SearchAnalyticsRepository", "TrendingQueryRepository", "SearchSuggestionRepository",
]
