"""
Async OpenSearch client factory with index management and health helpers.
"""
from __future__ import annotations

from typing import Any

from opensearchpy import AsyncOpenSearch

from app.core.config import settings
from app.core.logging import logger

_opensearch_client: AsyncOpenSearch | None = None


def get_opensearch_client() -> AsyncOpenSearch:
    """Return the shared OpenSearch client (lazy-initialised)."""
    global _opensearch_client
    if _opensearch_client is None:
        parsed = _parse_url(settings.OPENSEARCH_URL)
        kwargs: dict[str, Any] = {
            "hosts": [parsed],
            "http_compress": True,
            "use_ssl": parsed.get("scheme") == "https",
            "verify_certs": settings.OPENSEARCH_VERIFY_SSL,
            "timeout": 30,
            "max_retries": 3,
            "retry_on_timeout": True,
        }
        if settings.OPENSEARCH_USERNAME and settings.OPENSEARCH_PASSWORD:
            kwargs["http_auth"] = (
                settings.OPENSEARCH_USERNAME,
                settings.OPENSEARCH_PASSWORD,
            )
        _opensearch_client = AsyncOpenSearch(**kwargs)
    return _opensearch_client


def _parse_url(url: str) -> dict[str, Any]:
    """Parse the OpenSearch URL into a host dict."""
    from urllib.parse import urlparse
    parsed = urlparse(url)
    return {
        "scheme": parsed.scheme or "http",
        "host": parsed.hostname or "localhost",
        "port": parsed.port or 9200,
    }


async def check_opensearch_connection() -> bool:
    """Ping OpenSearch and return True if healthy."""
    try:
        client = get_opensearch_client()
        info = await client.cluster.health(params={"timeout": 5})
        return info.get("status") in ("green", "yellow")
    except Exception as exc:
        logger.warning(f"OpenSearch health check failed: {exc}")
        return False


async def close_opensearch() -> None:
    """Close the shared OpenSearch client."""
    global _opensearch_client
    if _opensearch_client is not None:
        await _opensearch_client.close()
        _opensearch_client = None
        logger.info("OpenSearch connection closed.")


# ---------------------------------------------------------------------------
# Index definitions
# ---------------------------------------------------------------------------
PAGES_INDEX_MAPPING = {
    "settings": {
        "number_of_shards": 2,
        "number_of_replicas": 1,
        "analysis": {
            "analyzer": {
                "custom_english": {
                    "type": "custom",
                    "tokenizer": "standard",
                    "filter": ["lowercase", "stop", "snowball"],
                }
            }
        },
    },
    "mappings": {
        "properties": {
            "url": {"type": "keyword"},
            "canonical_url": {"type": "keyword"},
            "domain": {"type": "keyword"},
            "title": {"type": "text", "analyzer": "custom_english", "fields": {"keyword": {"type": "keyword", "ignore_above": 1024}}},
            "description": {"type": "text", "analyzer": "custom_english"},
            "content": {"type": "text", "analyzer": "custom_english"},
            "headings": {"type": "text"},
            "keywords": {"type": "keyword"},
            "language": {"type": "keyword"},
            "content_type": {"type": "keyword"},
            "page_rank": {"type": "float"},
            "quality_score": {"type": "float"},
            "freshness_score": {"type": "float"},
            "click_through_rate": {"type": "float"},
            "domain_authority": {"type": "float"},
            "spam_score": {"type": "float"},
            "is_https": {"type": "boolean"},
            "is_mobile_friendly": {"type": "boolean"},
            "is_active": {"type": "boolean"},
            "is_duplicate": {"type": "boolean"},
            "word_count": {"type": "integer"},
            "inbound_links": {"type": "integer"},
            "outbound_links": {"type": "integer"},
            "published_at": {"type": "date"},
            "crawled_at": {"type": "date"},
            "updated_at": {"type": "date"},
            "author": {"type": "keyword"},
            "tags": {"type": "keyword"},
            "embedding": {
                "type": "knn_vector",
                "dimension": 1536,
                "method": {
                    "name": "hnsw",
                    "space_type": "cosinesimil",
                    "engine": "nmslib",
                    "parameters": {"ef_construction": 128, "m": 24},
                },
            },
        }
    },
}

NEWS_INDEX_MAPPING = {
    "settings": {"number_of_shards": 1, "number_of_replicas": 1},
    "mappings": {
        "properties": {
            "url": {"type": "keyword"},
            "domain": {"type": "keyword"},
            "title": {"type": "text", "analyzer": "standard"},
            "description": {"type": "text"},
            "content": {"type": "text"},
            "author": {"type": "keyword"},
            "source_name": {"type": "keyword"},
            "language": {"type": "keyword"},
            "category": {"type": "keyword"},
            "tags": {"type": "keyword"},
            "published_at": {"type": "date"},
            "crawled_at": {"type": "date"},
            "sentiment_score": {"type": "float"},
        }
    },
}

SUGGEST_INDEX_MAPPING = {
    "settings": {"number_of_shards": 1, "number_of_replicas": 1},
    "mappings": {
        "properties": {
            "suggest": {"type": "completion", "analyzer": "simple", "max_input_length": 500},
            "query": {"type": "keyword"},
            "weight": {"type": "integer"},
        }
    },
}


async def setup_indices() -> None:
    """Create all required OpenSearch indices if they don't exist."""
    client = get_opensearch_client()
    indices = {
        settings.OPENSEARCH_PAGES_INDEX: PAGES_INDEX_MAPPING,
        settings.OPENSEARCH_NEWS_INDEX: NEWS_INDEX_MAPPING,
        settings.OPENSEARCH_SUGGEST_INDEX: SUGGEST_INDEX_MAPPING,
    }

    for index_name, mapping in indices.items():
        try:
            exists = await client.indices.exists(index=index_name)
            if not exists:
                await client.indices.create(index=index_name, body=mapping)
                logger.info(f"Created OpenSearch index: {index_name}")
            else:
                logger.debug(f"OpenSearch index already exists: {index_name}")
        except Exception as exc:
            logger.error(f"Failed to create index {index_name}: {exc}")
