"""
Configurable weighted ranking service.
Combines BM25, PageRank, freshness, CTR, domain authority, and AI quality scores.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class RankingWeights:
    """Configurable weights for each ranking signal."""
    bm25: float = 0.35
    page_rank: float = 0.15
    freshness: float = 0.15
    ctr: float = 0.10
    domain_authority: float = 0.10
    quality_score: float = 0.10
    is_https: float = 0.03
    is_mobile_friendly: float = 0.02


DEFAULT_WEIGHTS = RankingWeights()


class RankingService:
    """
    Post-retrieval ranking service.
    Applies a configurable weighted formula on top of OpenSearch BM25 scores.
    """

    def __init__(self, weights: RankingWeights | None = None) -> None:
        self.weights = weights or DEFAULT_WEIGHTS

    def rerank(
        self,
        results: list[dict[str, Any]],
        query: str,
        *,
        user_context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Rerank a list of search result dicts using the weighted formula.
        Expects each result to have _score and _source fields (OpenSearch format).
        Returns results sorted by composite_score descending.
        """
        for result in results:
            result["_composite_score"] = self._composite_score(result)

        results.sort(key=lambda r: r["_composite_score"], reverse=True)
        return results

    def _composite_score(self, result: dict[str, Any]) -> float:
        src = result.get("_source", {})
        bm25_score = min(result.get("_score", 0.0) or 0.0, 10.0) / 10.0  # normalise 0-1

        page_rank = min(float(src.get("page_rank", 0.0)), 1.0)
        freshness = self._freshness_score(src.get("published_at"))
        ctr = min(float(src.get("click_through_rate", 0.0)), 1.0)
        domain_auth = min(float(src.get("domain_authority", 0.0)), 1.0)
        quality = min(float(src.get("quality_score", 0.0)), 1.0)
        https_bonus = 1.0 if src.get("is_https") else 0.0
        mobile_bonus = 1.0 if src.get("is_mobile_friendly") else 0.0

        w = self.weights
        score = (
            w.bm25 * bm25_score
            + w.page_rank * page_rank
            + w.freshness * freshness
            + w.ctr * ctr
            + w.domain_authority * domain_auth
            + w.quality_score * quality
            + w.is_https * https_bonus
            + w.is_mobile_friendly * mobile_bonus
        )
        return round(score, 6)

    def _freshness_score(self, published_at: str | datetime | None) -> float:
        """Decay function: pages published recently get a higher freshness score."""
        if not published_at:
            return 0.2  # unknown freshness

        try:
            if isinstance(published_at, str):
                from dateutil import parser
                dt = parser.parse(published_at)
            else:
                dt = published_at

            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)

            age_days = (datetime.now(tz=timezone.utc) - dt).days

            if age_days <= 1:
                return 1.0
            elif age_days <= 7:
                return 0.85
            elif age_days <= 30:
                return 0.65
            elif age_days <= 90:
                return 0.45
            elif age_days <= 365:
                return 0.25
            else:
                return 0.10
        except Exception:
            return 0.2

    def spam_penalty(self, result: dict[str, Any]) -> float:
        """Return a penalty multiplier (0-1) for spam signals."""
        src = result.get("_source", {})
        spam_score = float(src.get("spam_score", 0.0))
        if spam_score > 0.8:
            return 0.1
        elif spam_score > 0.5:
            return 0.5
        return 1.0

    def duplicate_penalty(self, result: dict[str, Any]) -> float:
        """Penalise near-duplicate content."""
        if result.get("_source", {}).get("is_duplicate"):
            return 0.3
        return 1.0
