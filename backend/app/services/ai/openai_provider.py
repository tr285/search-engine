"""
OpenAI implementation of AIProvider.
Uses openai Python SDK with async support.
"""
from __future__ import annotations

import asyncio
from typing import Any

from app.core.config import settings
from app.core.exceptions import AIServiceError, EmbeddingError
from app.core.logging import logger
from app.core.metrics import AI_ERRORS_TOTAL, AI_REQUEST_DURATION_SECONDS, AI_REQUESTS_TOTAL, AI_TOKENS_USED_TOTAL
from app.services.ai.ai_provider import AIProvider, ChatMessage, EmbeddingResult, GenerationResult


class OpenAIProvider(AIProvider):
    """OpenAI GPT + text-embedding-3-small provider."""

    def __init__(self) -> None:
        if not settings.OPENAI_API_KEY:
            raise AIServiceError("OPENAI_API_KEY is not configured.")
        try:
            from openai import AsyncOpenAI
            self._client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        except ImportError:
            raise AIServiceError("openai package is not installed.")

        self._model = settings.OPENAI_MODEL
        self._embedding_model = settings.OPENAI_EMBEDDING_MODEL
        self._max_tokens = settings.OPENAI_MAX_TOKENS
        self._temperature = settings.OPENAI_TEMPERATURE
        self._embedding_dim = 1536  # text-embedding-3-small

    @property
    def embedding_dimension(self) -> int:
        return self._embedding_dim

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        stream: bool = False,
    ) -> GenerationResult:
        oai_messages = [{"role": m.role, "content": m.content} for m in messages]
        AI_REQUESTS_TOTAL.labels(operation="generate", model=self._model).inc()

        with AI_REQUEST_DURATION_SECONDS.labels(operation="generate").time():
            try:
                response = await self._client.chat.completions.create(
                    model=self._model,
                    messages=oai_messages,  # type: ignore[arg-type]
                    max_tokens=max_tokens or self._max_tokens,
                    temperature=temperature if temperature is not None else self._temperature,
                    stream=False,
                )
                usage = response.usage
                if usage:
                    AI_TOKENS_USED_TOTAL.labels(
                        operation="generate", model=self._model
                    ).inc(usage.total_tokens)

                choice = response.choices[0]
                return GenerationResult(
                    text=choice.message.content or "",
                    token_count=usage.total_tokens if usage else 0,
                    model=self._model,
                    finish_reason=choice.finish_reason or "stop",
                )
            except Exception as exc:
                AI_ERRORS_TOTAL.labels(error_type=type(exc).__name__).inc()
                logger.error(f"OpenAI generation failed: {exc}")
                raise AIServiceError(f"Generation failed: {exc}") from exc

    async def embed(self, text: str) -> EmbeddingResult:
        AI_REQUESTS_TOTAL.labels(operation="embed", model=self._embedding_model).inc()
        with AI_REQUEST_DURATION_SECONDS.labels(operation="embed").time():
            try:
                # Truncate to avoid token limit
                text = text[:8000]
                response = await self._client.embeddings.create(
                    model=self._embedding_model,
                    input=text,
                )
                usage = response.usage
                if usage:
                    AI_TOKENS_USED_TOTAL.labels(
                        operation="embed", model=self._embedding_model
                    ).inc(usage.total_tokens)

                return EmbeddingResult(
                    embedding=response.data[0].embedding,
                    token_count=usage.total_tokens if usage else 0,
                    model=self._embedding_model,
                )
            except Exception as exc:
                AI_ERRORS_TOTAL.labels(error_type=type(exc).__name__).inc()
                logger.error(f"OpenAI embedding failed: {exc}")
                raise EmbeddingError(f"Embedding failed: {exc}") from exc

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        if not texts:
            return []
        AI_REQUESTS_TOTAL.labels(operation="embed_batch", model=self._embedding_model).inc()
        try:
            truncated = [t[:8000] for t in texts]
            response = await self._client.embeddings.create(
                model=self._embedding_model,
                input=truncated,
            )
            usage = response.usage
            if usage:
                AI_TOKENS_USED_TOTAL.labels(
                    operation="embed_batch", model=self._embedding_model
                ).inc(usage.total_tokens)

            per_token = (usage.total_tokens // len(texts)) if usage else 0
            return [
                EmbeddingResult(
                    embedding=item.embedding,
                    token_count=per_token,
                    model=self._embedding_model,
                )
                for item in response.data
            ]
        except Exception as exc:
            AI_ERRORS_TOTAL.labels(error_type=type(exc).__name__).inc()
            logger.error(f"OpenAI batch embedding failed: {exc}")
            raise EmbeddingError(f"Batch embedding failed: {exc}") from exc


# ---------------------------------------------------------------------------
# Provider factory
# ---------------------------------------------------------------------------
_provider_instance: AIProvider | None = None


def get_ai_provider() -> AIProvider:
    """Return the configured AI provider singleton."""
    global _provider_instance
    if _provider_instance is None:
        provider = settings.AI_PROVIDER
        if provider == "openai":
            _provider_instance = OpenAIProvider()
        else:
            raise AIServiceError(f"Unknown AI provider: {provider!r}")
    return _provider_instance
