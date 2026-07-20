"""
Embedding generation service.
Generates text embeddings and stores them in OpenSearch knn_vector fields.
"""
from __future__ import annotations

from typing import Any

from app.core.logging import logger
from app.services.ai.openai_provider import get_ai_provider


class EmbeddingService:
    """Generates and manages text embeddings for semantic search."""

    def __init__(self) -> None:
        self._provider = get_ai_provider()

    @property
    def dimension(self) -> int:
        return self._provider.embedding_dimension

    async def embed_text(self, text: str) -> list[float]:
        """Embed a single text and return the vector."""
        result = await self._provider.embed(text)
        return result.embedding

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple texts and return list of vectors."""
        results = await self._provider.embed_batch(texts)
        return [r.embedding for r in results]

    async def embed_page(self, page: dict[str, Any]) -> list[float]:
        """
        Embed a page by concatenating its most important textual fields.
        Truncated to avoid token limits.
        """
        parts = []
        if page.get("title"):
            parts.append(page["title"])
        if page.get("description"):
            parts.append(page["description"])
        if page.get("content"):
            parts.append(page["content"][:3000])

        combined = " | ".join(parts)
        if not combined.strip():
            logger.warning(f"Empty content for embedding: {page.get('url', 'unknown')}")
            # Return zero vector
            return [0.0] * self.dimension

        return await self.embed_text(combined)
