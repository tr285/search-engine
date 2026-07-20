"""
Unit tests for search schemas, ranking service, and content extractor.
"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.search import SearchRequest, SearchType, SafeSearch
from app.services.search.ranking_service import RankingService, RankingWeights
from app.services.crawler.extractor import ContentExtractor


# ---------------------------------------------------------------------------
# Schema tests
# ---------------------------------------------------------------------------
class TestSearchRequest:
    def test_valid_request(self) -> None:
        req = SearchRequest(q="python async fastapi")
        assert req.q == "python async fastapi"
        assert req.type == SearchType.WEB
        assert req.page == 1
        assert req.per_page == 10

    def test_strip_whitespace(self) -> None:
        req = SearchRequest(q="  spaces around  ")
        assert req.q == "spaces around"

    def test_invalid_empty_query(self) -> None:
        with pytest.raises(ValidationError):
            SearchRequest(q="")

    def test_invalid_page_too_high(self) -> None:
        with pytest.raises(ValidationError):
            SearchRequest(q="test", page=101)

    def test_invalid_per_page(self) -> None:
        with pytest.raises(ValidationError):
            SearchRequest(q="test", per_page=0)


# ---------------------------------------------------------------------------
# Ranking service tests
# ---------------------------------------------------------------------------
class TestRankingService:
    def setup_method(self) -> None:
        self.svc = RankingService()

    def _make_result(
        self,
        score: float = 5.0,
        page_rank: float = 0.5,
        published_at: str | None = None,
        is_https: bool = True,
    ) -> dict:
        return {
            "_score": score,
            "_source": {
                "page_rank": page_rank,
                "quality_score": 0.7,
                "is_https": is_https,
                "is_mobile_friendly": True,
                "click_through_rate": 0.05,
                "domain_authority": 0.6,
                "published_at": published_at,
                "spam_score": 0.0,
            },
        }

    def test_rerank_returns_sorted(self) -> None:
        results = [
            self._make_result(score=1.0, page_rank=0.1),
            self._make_result(score=9.0, page_rank=0.9),
            self._make_result(score=5.0, page_rank=0.5),
        ]
        ranked = self.svc.rerank(results, "test query")
        scores = [r["_composite_score"] for r in ranked]
        assert scores == sorted(scores, reverse=True)

    def test_https_bonus(self) -> None:
        https = self._make_result(is_https=True)
        http = self._make_result(is_https=False)
        score_https = self.svc._composite_score(https)
        score_http = self.svc._composite_score(http)
        assert score_https > score_http

    def test_fresh_content_scores_higher(self) -> None:
        from datetime import datetime, timezone, timedelta
        today = datetime.now(tz=timezone.utc).isoformat()
        old_date = (datetime.now(tz=timezone.utc) - timedelta(days=500)).isoformat()

        fresh = self._make_result(published_at=today)
        old = self._make_result(published_at=old_date)

        score_fresh = self.svc._composite_score(fresh)
        score_old = self.svc._composite_score(old)
        assert score_fresh > score_old

    def test_freshness_score_recent(self) -> None:
        from datetime import datetime, timezone
        now = datetime.now(tz=timezone.utc).isoformat()
        score = self.svc._freshness_score(now)
        assert score == 1.0

    def test_freshness_score_old(self) -> None:
        score = self.svc._freshness_score("2020-01-01T00:00:00Z")
        assert score <= 0.25

    def test_spam_penalty(self) -> None:
        high_spam = {"_source": {"spam_score": 0.9}}
        penalty = self.svc.spam_penalty(high_spam)
        assert penalty == 0.1


# ---------------------------------------------------------------------------
# Content extractor tests
# ---------------------------------------------------------------------------
class TestContentExtractor:
    def setup_method(self) -> None:
        self.extractor = ContentExtractor()

    def test_extract_title(self) -> None:
        html = "<html><head><title>Test Page</title></head><body></body></html>"
        result = self.extractor.extract(html, "https://example.com")
        assert result["title"] == "Test Page"

    def test_extract_og_title_overrides(self) -> None:
        html = """<html><head>
            <title>Original</title>
            <meta property="og:title" content="OG Title"/>
        </head><body></body></html>"""
        result = self.extractor.extract(html, "https://example.com")
        assert result["title"] == "OG Title"

    def test_extract_description(self) -> None:
        html = """<html><head>
            <meta name="description" content="A great page"/>
        </head><body></body></html>"""
        result = self.extractor.extract(html, "https://example.com")
        assert result["description"] == "A great page"

    def test_extract_language(self) -> None:
        html = '<html lang="fr-FR"><head></head><body></body></html>'
        result = self.extractor.extract(html, "https://example.com")
        assert result["language"] == "fr"

    def test_extract_links(self) -> None:
        html = """<html><body>
            <a href="/internal">Internal</a>
            <a href="https://external.com/page">External</a>
        </body></html>"""
        result = self.extractor.extract(html, "https://example.com")
        internal = result["internal_links"]
        external = result["external_links"]
        assert any("example.com" in l for l in internal)
        assert any("external.com" in l for l in external)

    def test_extract_images(self) -> None:
        html = """<html><body>
            <img src="/img/photo.jpg" alt="A photo" width="800" height="600"/>
        </body></html>"""
        result = self.extractor.extract(html, "https://example.com")
        assert len(result["images"]) == 1
        img = result["images"][0]
        assert img["alt_text"] == "A photo"
        assert "example.com" in img["url"]

    def test_is_https(self) -> None:
        html = "<html><body></body></html>"
        result = self.extractor.extract(html, "https://example.com")
        assert result["is_https"] is True

        result_http = self.extractor.extract(html, "http://example.com")
        assert result_http["is_https"] is False

    def test_extract_json_ld(self) -> None:
        html = """<html><head>
        <script type="application/ld+json">
        {"@type": "Article", "headline": "Breaking news"}
        </script>
        </head><body></body></html>"""
        result = self.extractor.extract(html, "https://example.com")
        assert len(result["structured_data"]) == 1
        assert result["structured_data"][0]["@type"] == "Article"
