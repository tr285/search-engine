"""
Robots.txt fetching, parsing, and caching.
Uses urllib.robotparser with async HTTPX fetching and Redis caching.
"""
from __future__ import annotations

import urllib.robotparser
from urllib.parse import urljoin, urlparse

import httpx

from app.core.config import settings
from app.core.logging import logger
from app.core.redis import RedisCache

_cache = RedisCache(namespace="robots", default_ttl=86400)  # 24-hour cache


class RobotsService:
    """Fetch, parse, and cache robots.txt for any domain."""

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            timeout=10.0, follow_redirects=True, verify=False
        )

    async def is_allowed(
        self,
        url: str,
        user_agent: str | None = None,
    ) -> bool:
        """Return True if the URL is allowed to be crawled per robots.txt."""
        ua = user_agent or settings.CRAWLER_USER_AGENT
        robots_url = self._robots_url(url)

        parser = await self._get_parser(robots_url)
        if parser is None:
            return True  # If robots.txt is inaccessible, allow crawling

        return parser.can_fetch(ua, url)

    async def get_crawl_delay(self, url: str) -> float:
        """Return the crawl-delay directive for this domain, or the default."""
        robots_url = self._robots_url(url)
        parser = await self._get_parser(robots_url)
        if parser is None:
            return settings.CRAWLER_DELAY_SECONDS

        delay = parser.crawl_delay(settings.CRAWLER_USER_AGENT)
        return float(delay) if delay is not None else settings.CRAWLER_DELAY_SECONDS

    async def get_sitemaps(self, url: str) -> list[str]:
        """Return sitemap URLs declared in robots.txt."""
        robots_url = self._robots_url(url)
        parser = await self._get_parser(robots_url)
        if parser is None:
            return []
        return list(parser.site_maps() or [])

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------
    def _robots_url(self, url: str) -> str:
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}/robots.txt"

    async def _get_parser(self, robots_url: str) -> urllib.robotparser.RobotFileParser | None:
        cached_content = await _cache.get(robots_url)
        if cached_content is not None:
            return self._parse_content(robots_url, cached_content)

        content = await self._fetch_robots(robots_url)
        if content is not None:
            await _cache.set(robots_url, content)
        return self._parse_content(robots_url, content)

    async def _fetch_robots(self, robots_url: str) -> str | None:
        try:
            response = await self._client.get(robots_url)
            if response.status_code == 200:
                return response.text
            return ""  # Non-200 = treat as empty (allow all)
        except Exception as exc:
            logger.debug(f"Could not fetch robots.txt from {robots_url}: {exc}")
            return None

    def _parse_content(
        self, url: str, content: str | None
    ) -> urllib.robotparser.RobotFileParser | None:
        if content is None:
            return None
        parser = urllib.robotparser.RobotFileParser()
        parser.set_url(url)
        parser.parse(content.splitlines())
        return parser
