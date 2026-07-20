"""
Abstract AI provider interface.
Swap implementations by changing settings.AI_PROVIDER.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class EmbeddingResult:
    embedding: list[float]
    token_count: int
    model: str


@dataclass
class GenerationResult:
    text: str
    token_count: int
    model: str
    finish_reason: str = "stop"


@dataclass
class ChatMessage:
    role: str  # system | user | assistant
    content: str


class AIProvider(ABC):
    """Abstract interface for LLM-backed AI operations."""

    @abstractmethod
    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        stream: bool = False,
    ) -> GenerationResult:
        """Generate a response from a list of chat messages."""
        ...

    @abstractmethod
    async def embed(self, text: str) -> EmbeddingResult:
        """Generate an embedding vector for the given text."""
        ...

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        """Generate embeddings for a batch of texts."""
        ...

    @property
    @abstractmethod
    def embedding_dimension(self) -> int:
        """Return the dimensionality of the embedding model."""
        ...


def get_ai_provider() -> AIProvider:
    """Factory: return the configured AI provider singleton."""
    from app.core.config import settings

    provider = settings.AI_PROVIDER.lower()

    if provider == "openai":
        from app.services.ai.openai_provider import OpenAIProvider
        return OpenAIProvider()

    raise ValueError(
        f"Unsupported AI_PROVIDER: {provider!r}. "
        "Valid options: 'openai'"
    )

