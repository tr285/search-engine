"""
Async web crawler using HTTPX + optional Playwright for JS rendering.
Implements: robots.txt respect, rate limiting, retry, redirect handling,
user-agent rotation, proxy support, duplicate URL detection.
"""
from __future__ import annotations

import asyncio
import hashlib
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from fake_useragent import UserAgent
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.exceptions import CrawlError
from app.core.logging import logger
from app.core.metrics import (
    CRAWL_DURATION_SECONDS, CRAWL_ERRORS_TOTAL, CRAWL_PAGES_PROCESSED_TOTAL,
)
from app.services.crawler.extractor import ContentExtractor
from app.services.crawler.robots_service import RobotsService

_ua = UserAgent()


class CrawlResult:
    """Result of crawling a single URL."""

    def __init__(
        self,
        url: str,
        status_code: int,
        html: str | None,
        extracted: dict[str, Any],
        crawled_at: datetime,
        response_time_ms: int,
        redirected_to: str | None = None,
        error: str | None = None,
    ) -> None:
        self.url = url
        self.status_code = status_code
        self.html = html
        self.extracted = extracted
        self.crawled_at = crawled_at
        self.response_time_ms = response_time_ms
        self.redirected_to = redirected_to
        self.error = error

    @property
    def success(self) -> bool:
        return self.status_code == 200 and self.error is None


class AsyncCrawler:
    """
    Production async crawler with:
    - HTTPX async HTTP client
    - Optional Playwright JS rendering
    - Robots.txt compliance
    - Rate limiting per domain
    - User-agent rotation
    - Proxy support
    - Retry with exponential backoff
    - Duplicate URL tracking
    """

    def __init__(self) -> None:
        self._extractor = ContentExtractor()
        self._robots = RobotsService()
        self._seen_urls: set[str] = set()
        self._domain_last_request: dict[str, float] = defaultdict(float)
        self._semaphore = asyncio.Semaphore(settings.CRAWLER_CONCURRENCY)

        # Build HTTPX client
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.CRAWLER_TIMEOUT_SECONDS),
            follow_redirects=True,
            max_redirects=5,
            headers={
                "User-Agent": settings.CRAWLER_USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
                "Accept-Encoding": "gzip, deflate, br",
            },
            verify=False,
            limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
        )

        if settings.PROXY_ENABLED and settings.PROXY_LIST:
            self._proxies = settings.PROXY_LIST
        else:
            self._proxies: list[str] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    async def crawl_url(
        self,
        url: str,
        *,
        enable_js: bool = False,
        depth: int = 0,
    ) -> CrawlResult:
        """Crawl a single URL and return structured CrawlResult."""
        url = self._normalize_url(url)

        async with self._semaphore:
            await self._rate_limit(url)
            return await self._fetch_and_extract(url, enable_js=enable_js, depth=depth)

    async def crawl_domain(
        self,
        start_url: str,
        *,
        max_depth: int = 3,
        max_pages: int = 500,
        enable_js: bool = False,
        on_page_crawled: Any = None,
    ) -> list[CrawlResult]:
        """
        BFS crawl of a domain starting from start_url.
        Calls on_page_crawled(result) for each crawled page.
        """
        results: list[CrawlResult] = []
        queue: list[tuple[str, int]] = [(start_url, 0)]
        self._seen_urls.clear()

        while queue and len(results) < max_pages:
            url, depth = queue.pop(0)
            if depth > max_depth or url in self._seen_urls:
                continue

            self._seen_urls.add(url)

            # Check robots.txt
            if settings.CRAWLER_RESPECT_ROBOTS:
                allowed = await self._robots.is_allowed(url)
                if not allowed:
                    logger.debug(f"Robots.txt disallowed: {url}")
                    continue

            result = await self.crawl_url(url, enable_js=enable_js, depth=depth)
            results.append(result)

            if on_page_crawled and result.success:
                try:
                    await on_page_crawled(result)
                except Exception as exc:
                    logger.warning(f"on_page_crawled callback failed: {exc}")

            # Enqueue discovered internal links
            if result.success and depth < max_depth:
                domain = urlparse(start_url).netloc
                for link in result.extracted.get("internal_links", [])[:50]:
                    link_domain = urlparse(link).netloc
                    if link_domain == domain and link not in self._seen_urls:
                        queue.append((link, depth + 1))

        return results

    # ------------------------------------------------------------------
    # Core fetch
    # ------------------------------------------------------------------
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    async def _fetch_and_extract(
        self, url: str, *, enable_js: bool = False, depth: int = 0
    ) -> CrawlResult:
        start_ms = time.perf_counter()
        crawled_at = datetime.now(tz=timezone.utc)

        try:
            if enable_js and settings.CRAWLER_ENABLE_JS:
                html, status_code, final_url = await self._fetch_with_playwright(url)
            else:
                html, status_code, final_url = await self._fetch_with_httpx(url)

            elapsed_ms = int((time.perf_counter() - start_ms) * 1000)

            extracted: dict[str, Any] = {}
            if html and status_code == 200:
                extracted = self._extractor.extract(html, final_url)
                # Compute word count
                content = extracted.get("content", "")
                extracted["word_count"] = len(content.split()) if content else 0
                extracted["content_hash"] = hashlib.sha256(
                    (content or "").encode()
                ).hexdigest()

            CRAWL_PAGES_PROCESSED_TOTAL.labels(
                content_type="html", status_code=str(status_code)
            ).inc()
            CRAWL_DURATION_SECONDS.observe(elapsed_ms / 1000)

            return CrawlResult(
                url=url,
                status_code=status_code,
                html=html,
                extracted=extracted,
                crawled_at=crawled_at,
                response_time_ms=elapsed_ms,
                redirected_to=final_url if final_url != url else None,
            )

        except Exception as exc:
            CRAWL_ERRORS_TOTAL.labels(error_type=type(exc).__name__).inc()
            elapsed_ms = int((time.perf_counter() - start_ms) * 1000)
            logger.warning(f"Crawl failed for {url}: {exc}")
            return CrawlResult(
                url=url,
                status_code=0,
                html=None,
                extracted={},
                crawled_at=crawled_at,
                response_time_ms=elapsed_ms,
                error=str(exc),
            )

    async def _fetch_with_httpx(
        self, url: str
    ) -> tuple[str | None, int, str]:
        """Fetch a page using HTTPX."""
        # Rotate user-agent
        headers = {"User-Agent": _ua.random}

        # Optional proxy
        proxy = None
        if self._proxies:
            import random
            proxy = random.choice(self._proxies)

        try:
            response = await self._client.get(url, headers=headers)
            return response.text, response.status_code, str(response.url)
        except httpx.TooManyRedirects:
            raise CrawlError(f"Too many redirects: {url}")
        except httpx.TimeoutException:
            raise CrawlError(f"Timeout fetching: {url}")
        except httpx.RequestError as exc:
            raise CrawlError(f"Request error: {exc}") from exc

    async def _fetch_with_playwright(
        self, url: str
    ) -> tuple[str | None, int, str]:
        """Fetch a page with JS rendering via Playwright."""
        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await getattr(p, settings.PLAYWRIGHT_BROWSER).launch(headless=True)
                page = await browser.new_page()
                await page.set_extra_http_headers({"User-Agent": _ua.random})
                response = await page.goto(url, timeout=settings.CRAWLER_TIMEOUT_SECONDS * 1000)
                html = await page.content()
                status = response.status if response else 200
                final_url = page.url
                await browser.close()
                return html, status, final_url
        except Exception as exc:
            logger.warning(f"Playwright fetch failed for {url}, falling back to HTTPX: {exc}")
            return await self._fetch_with_httpx(url)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    async def _rate_limit(self, url: str) -> None:
        domain = urlparse(url).netloc
        delay = settings.CRAWLER_DELAY_SECONDS
        last = self._domain_last_request[domain]
        elapsed = time.monotonic() - last
        if elapsed < delay:
            await asyncio.sleep(delay - elapsed)
        self._domain_last_request[domain] = time.monotonic()

    def _normalize_url(self, url: str) -> str:
        parsed = urlparse(url)
        # Remove fragments
        return parsed._replace(fragment="").geturl()

    async def close(self) -> None:
        await self._client.aclose()
