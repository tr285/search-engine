"""
Full content extractor using BeautifulSoup4.
Extracts: title, meta, headings, paragraphs, links, images, JSON-LD,
Open Graph, Twitter Cards, breadcrumbs, author, language, dates.
"""
from __future__ import annotations

import hashlib
import re
import json
from datetime import datetime
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from app.core.logging import logger


class ContentExtractor:
    """Extract structured content from raw HTML."""

    def extract(self, html: str, base_url: str) -> dict[str, Any]:
        """
        Parse HTML and extract all relevant content and metadata.
        Returns a rich dict ready for the Page model.
        """
        try:
            soup = BeautifulSoup(html, "lxml")
        except Exception:
            soup = BeautifulSoup(html, "html.parser")

        return {
            "title": self._extract_title(soup),
            "description": self._extract_description(soup),
            "keywords": self._extract_keywords(soup),
            "canonical_url": self._extract_canonical(soup, base_url),
            "language": self._extract_language(soup),
            "charset": self._extract_charset(soup),
            "author": self._extract_author(soup),
            "published_at": self._extract_published_date(soup),
            "headings": self._extract_headings(soup),

            "internal_links": self._extract_links(soup, base_url, internal=True),
            "external_links": self._extract_links(soup, base_url, internal=False),
            "images": self._extract_images(soup, base_url),
            "structured_data": self._extract_json_ld(soup),
            "open_graph": self._extract_open_graph(soup),
            "twitter_card": self._extract_twitter_card(soup),
            "breadcrumbs": self._extract_breadcrumbs(soup),
            "is_https": base_url.startswith("https://"),
            "content": self._extract_text_content(soup),
            "word_count": 0,  # computed after content
        }

    # ------------------------------------------------------------------
    # Core fields
    # ------------------------------------------------------------------
    def _extract_title(self, soup: BeautifulSoup) -> str | None:
        # OG title > <title> > h1
        og = soup.find("meta", property="og:title")
        if og and og.get("content"):  # type: ignore[union-attr]
            return str(og["content"]).strip()  # type: ignore[index]

        title_tag = soup.find("title")
        if title_tag:
            return title_tag.get_text(strip=True)

        h1 = soup.find("h1")
        return h1.get_text(strip=True) if h1 else None

    def _extract_description(self, soup: BeautifulSoup) -> str | None:
        for selector in [
            ("meta", {"name": "description"}),
            ("meta", {"property": "og:description"}),
            ("meta", {"name": "twitter:description"}),
        ]:
            tag = soup.find(selector[0], selector[1])
            if tag and tag.get("content"):  # type: ignore[union-attr]
                return str(tag["content"]).strip()  # type: ignore[index]
        return None

    def _extract_keywords(self, soup: BeautifulSoup) -> list[str]:
        kw_tag = soup.find("meta", attrs={"name": "keywords"})
        if kw_tag and kw_tag.get("content"):  # type: ignore[union-attr]
            raw = str(kw_tag["content"])  # type: ignore[index]
            return [k.strip() for k in raw.split(",") if k.strip()][:20]
        return []

    def _extract_canonical(self, soup: BeautifulSoup, base_url: str) -> str | None:
        tag = soup.find("link", rel="canonical")
        if tag and tag.get("href"):  # type: ignore[union-attr]
            href = str(tag["href"])  # type: ignore[index]
            return urljoin(base_url, href)
        return None

    def _extract_language(self, soup: BeautifulSoup) -> str | None:
        html_tag = soup.find("html")
        if html_tag and html_tag.get("lang"):  # type: ignore[union-attr]
            return str(html_tag["lang"]).split("-")[0]  # type: ignore[index]
        meta_lang = soup.find("meta", attrs={"http-equiv": "content-language"})
        if meta_lang and meta_lang.get("content"):  # type: ignore[union-attr]
            return str(meta_lang["content"])[:5]  # type: ignore[index]
        return None

    def _extract_charset(self, soup: BeautifulSoup) -> str | None:
        meta = soup.find("meta", charset=True)
        if meta:
            return str(meta.get("charset", ""))  # type: ignore[return-value,arg-type]
        return None

    def _extract_author(self, soup: BeautifulSoup) -> str | None:
        for selector in [
            ("meta", {"name": "author"}),
            ("meta", {"property": "article:author"}),
        ]:
            tag = soup.find(selector[0], selector[1])
            if tag and tag.get("content"):  # type: ignore[union-attr]
                return str(tag["content"]).strip()  # type: ignore[index]

        # Schema.org author
        for item in soup.find_all(attrs={"itemprop": "author"}):
            name = item.find(attrs={"itemprop": "name"})
            if name:
                return name.get_text(strip=True)
        return None

    def _extract_published_date(self, soup: BeautifulSoup) -> str | None:
        selectors = [
            ("meta", {"property": "article:published_time"}),
            ("meta", {"name": "date"}),
            ("meta", {"name": "pubdate"}),
        ]
        for sel in selectors:
            tag = soup.find(sel[0], sel[1])
            if tag and tag.get("content"):  # type: ignore[union-attr]
                return str(tag["content"])  # type: ignore[index]

        time_tag = soup.find("time")
        if time_tag and time_tag.get("datetime"):  # type: ignore[union-attr]
            return str(time_tag["datetime"])  # type: ignore[index]
        return None

    # ------------------------------------------------------------------
    # Content
    # ------------------------------------------------------------------
    def _extract_headings(self, soup: BeautifulSoup) -> list[str]:
        headings = []
        for tag in soup.find_all(["h1", "h2", "h3"]):
            text = tag.get_text(strip=True)
            if text and len(text) > 2:
                headings.append(text)
        return headings[:50]

    def _extract_text_content(self, soup: BeautifulSoup) -> str:
        # Remove script, style, nav, footer, header, ads
        for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        # Find main content container
        for selector in ["main", "article", '[role="main"]', "#content", ".content", ".post"]:
            container = soup.select_one(selector)
            if container:
                return container.get_text(separator=" ", strip=True)

        return soup.get_text(separator=" ", strip=True)

    # ------------------------------------------------------------------
    # Links
    # ------------------------------------------------------------------
    def _extract_links(
        self, soup: BeautifulSoup, base_url: str, internal: bool
    ) -> list[str]:
        base_domain = urlparse(base_url).netloc
        links = set()

        for a in soup.find_all("a", href=True):
            href = str(a["href"]).strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            full_url = urljoin(base_url, href)
            parsed = urlparse(full_url)
            if parsed.scheme not in ("http", "https"):
                continue
            is_internal = parsed.netloc == base_domain
            if is_internal == internal:
                links.add(full_url)

        return list(links)[:200]

    # ------------------------------------------------------------------
    # Images
    # ------------------------------------------------------------------
    def _extract_images(self, soup: BeautifulSoup, base_url: str) -> list[dict[str, Any]]:
        images = []
        for img in soup.find_all("img")[:50]:
            src = img.get("src") or img.get("data-src")
            if not src:
                continue
            full_url = urljoin(base_url, str(src))
            images.append({
                "url": full_url,
                "alt_text": img.get("alt", ""),
                "title": img.get("title"),
                "width": img.get("width"),
                "height": img.get("height"),
            })
        return images

    # ------------------------------------------------------------------
    # Structured data
    # ------------------------------------------------------------------
    def _extract_json_ld(self, soup: BeautifulSoup) -> list[dict[str, Any]]:
        results = []
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.get_text())
                if isinstance(data, dict):
                    results.append(data)
                elif isinstance(data, list):
                    results.extend(data)
            except (json.JSONDecodeError, TypeError):
                pass
        return results

    def _extract_open_graph(self, soup: BeautifulSoup) -> dict[str, str]:
        og: dict[str, str] = {}
        for tag in soup.find_all("meta", property=re.compile(r"^og:")):
            prop = str(tag.get("property", ""))[3:]  # strip "og:"
            content = tag.get("content")
            if prop and content:
                og[prop] = str(content)
        return og

    def _extract_twitter_card(self, soup: BeautifulSoup) -> dict[str, str]:
        tc: dict[str, str] = {}
        for tag in soup.find_all("meta", attrs={"name": re.compile(r"^twitter:")}):
            name = str(tag.get("name", ""))[8:]  # strip "twitter:"
            content = tag.get("content")
            if name and content:
                tc[name] = str(content)
        return tc

    def _extract_breadcrumbs(self, soup: BeautifulSoup) -> list[dict[str, str]]:
        breadcrumbs = []
        nav = soup.find("nav", attrs={"aria-label": re.compile(r"breadcrumb", re.I)})
        if nav:
            for a in nav.find_all("a", href=True):
                breadcrumbs.append({
                    "label": a.get_text(strip=True),
                    "url": str(a["href"]),
                })
        return breadcrumbs
