"""
Autocomplete and search suggestion services backed by OpenSearch completion suggester
and Redis-cached popular queries.
"""
from __future__ import annotations

from app.core.config import settings
from app.core.logging import logger
from app.core.opensearch import get_opensearch_client
from app.core.redis import RedisCache


class AutocompleteService:
    """OpenSearch completion suggester + Redis cached query suggestions."""

    def __init__(self) -> None:
        self._client = get_opensearch_client()
        self._suggest_index = settings.OPENSEARCH_SUGGEST_INDEX
        self._cache = RedisCache(namespace="se:autocomplete", default_ttl=120)

    async def get_suggestions(
        self, prefix: str, limit: int = 10
    ) -> list[str]:
        """Return autocomplete suggestions for the given prefix."""
        if not prefix or len(prefix) < 2:
            return []

        cache_key = f"{prefix.lower()}:{limit}"
        cached = await self._cache.get(cache_key)
        if cached:
            return cached  # type: ignore[return-value]

        try:
            response = await self._client.search(
                index=self._suggest_index,
                body={
                    "_source": False,
                    "suggest": {
                        "query-suggest": {
                            "prefix": prefix.lower(),
                            "completion": {
                                "field": "suggest",
                                "size": limit,
                                "skip_duplicates": True,
                                "fuzzy": {"fuzziness": "AUTO"},
                            },
                        }
                    },
                },
            )
            options = (
                response.get("suggest", {})
                .get("query-suggest", [{}])[0]
                .get("options", [])
            )
            suggestions = [opt["_source"].get("query", opt["text"]) for opt in options]
            await self._cache.set(cache_key, suggestions)
            return suggestions
        except Exception as exc:
            logger.warning(f"Autocomplete failed for prefix={prefix!r}: {exc}")
            return []


class SuggestionService:
    """
    Broader suggestion service: related queries, spelling corrections,
    and "people also search for" suggestions.
    """

    def __init__(self) -> None:
        self._client = get_opensearch_client()
        self._pages_index = settings.OPENSEARCH_PAGES_INDEX
        self._cache = RedisCache(namespace="se:suggest", default_ttl=300)

    async def get_related_queries(self, query: str, limit: int = 5) -> list[str]:
        """Fetch related queries based on keyword co-occurrence in the index."""
        cache_key = f"related:{query.lower()}"
        cached = await self._cache.get(cache_key)
        if cached:
            return cached  # type: ignore[return-value]

        try:
            response = await self._client.search(
                index=self._pages_index,
                body={
                    "query": {
                        "more_like_this": {
                            "fields": ["title", "keywords", "description"],
                            "like": query,
                            "min_term_freq": 1,
                            "max_query_terms": 12,
                        }
                    },
                    "aggs": {
                        "related_keywords": {
                            "terms": {"field": "keywords", "size": limit * 2}
                        }
                    },
                    "size": 0,
                },
            )
            buckets = (
                response.get("aggregations", {})
                .get("related_keywords", {})
                .get("buckets", [])
            )
            related = [
                b["key"]
                for b in buckets
                if b["key"].lower() not in query.lower()
            ][:limit]
            await self._cache.set(cache_key, related)
            return related
        except Exception as exc:
            logger.warning(f"Related queries failed for query={query!r}: {exc}")
            return []

    async def get_spell_correction(self, query: str) -> str | None:
        """Return a corrected query if the original likely has typos."""
        try:
            response = await self._client.search(
                index=self._pages_index,
                body={
                    "suggest": {
                        "spell-check": {
                            "text": query,
                            "term": {
                                "field": "title",
                                "suggest_mode": "missing",
                                "min_word_length": 3,
                            },
                        }
                    }
                },
            )
            suggestions = response.get("suggest", {}).get("spell-check", [])
            corrections = []
            for token_suggest in suggestions:
                opts = token_suggest.get("options", [])
                if opts:
                    corrections.append(opts[0]["text"])
                else:
                    corrections.append(token_suggest.get("text", ""))
            corrected = " ".join(corrections)
            return corrected if corrected.lower() != query.lower() else None
        except Exception:
            return None
