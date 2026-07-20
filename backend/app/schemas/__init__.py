"""app/schemas/__init__.py — Export all schemas."""
from app.schemas.auth import (
    UserRegisterRequest, UserLoginRequest, TokenResponse,
    TokenRefreshRequest, APIKeyCreateRequest, APIKeyResponse, APIKeyCreateResponse,
)
from app.schemas.search import (
    SearchRequest, SearchResponse, SearchResult, AutocompleteResponse,
    TrendingResponse, SearchHistoryItem, AIAnswer, Facets, SearchType,
)
from app.schemas.page import PageRead, PageUpdate, PageSummary, ImageRead, VideoRead, PDFRead
from app.schemas.crawl import (
    CrawlURLRequest, CrawlDomainRequest, CrawlJobRead, CrawlStatusResponse,
)
from app.schemas.user import (
    UserRead, UserUpdate, UserProfileRead, UserProfileUpdate,
    UserPreferencesRead, UserPreferencesUpdate,
)
from app.schemas.analytics import (
    AnalyticsSummary, TrendingQueryRead, HealthResponse, StatsResponse,
)

__all__ = [
    "UserRegisterRequest", "UserLoginRequest", "TokenResponse",
    "TokenRefreshRequest", "APIKeyCreateRequest", "APIKeyResponse", "APIKeyCreateResponse",
    "SearchRequest", "SearchResponse", "SearchResult", "AutocompleteResponse",
    "TrendingResponse", "SearchHistoryItem", "AIAnswer", "Facets", "SearchType",
    "PageRead", "PageUpdate", "PageSummary", "ImageRead", "VideoRead", "PDFRead",
    "CrawlURLRequest", "CrawlDomainRequest", "CrawlJobRead", "CrawlStatusResponse",
    "UserRead", "UserUpdate", "UserProfileRead", "UserProfileUpdate",
    "UserPreferencesRead", "UserPreferencesUpdate",
    "AnalyticsSummary", "TrendingQueryRead", "HealthResponse", "StatsResponse",
]
