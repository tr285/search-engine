"""
RAG (Retrieval-Augmented Generation) service.
Orchestrates: retrieve relevant docs → augment prompt → generate answer.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.core.config import settings
from app.core.exceptions import AIServiceError
from app.core.logging import logger
from app.services.ai.ai_provider import ChatMessage, get_ai_provider
from app.schemas.search import AIAnswer

SYSTEM_PROMPT = """You are an AI search assistant. Your job is to provide accurate, \
concise answers based on the search results provided. 

Rules:
- Only use information from the provided search results.
- Cite sources using [1], [2], etc. inline.
- Be concise but comprehensive (2-4 paragraphs max).
- If the results don't contain enough information, say so clearly.
- Do not make up information.
- End with 2-3 follow-up questions the user might want to ask.
"""


class RAGService:
    """Retrieval-Augmented Generation pipeline for AI-powered search answers."""

    def __init__(self) -> None:
        self._provider = get_ai_provider()

    async def generate_answer(
        self,
        query: str,
        search_results: list[dict[str, Any]],
        *,
        max_sources: int = 5,
        language: str = "en",
    ) -> AIAnswer | None:
        """
        Generate an AI answer for the query using the top search results as context.
        Returns None if AI is unavailable or context is insufficient.
        """
        if not search_results:
            return None

        try:
            # Select top sources with content
            sources = [r for r in search_results[:max_sources] if r.get("description") or r.get("content")]
            if not sources:
                return None

            context = self._build_context(sources)
            prompt = self._build_prompt(query, context)

            result = await self._provider.generate(
                messages=[
                    ChatMessage(role="system", content=SYSTEM_PROMPT),
                    ChatMessage(role="user", content=prompt),
                ],
                max_tokens=1024,
                temperature=0.2,
            )

            answer_text, follow_ups = self._parse_response(result.text)

            cited_sources = [
                {"title": s.get("title", ""), "url": s.get("url", ""), "index": i + 1}
                for i, s in enumerate(sources)
            ]

            return AIAnswer(
                answer=answer_text,
                confidence=self._estimate_confidence(answer_text, sources),
                sources=cited_sources,
                follow_up_questions=follow_ups,
                generated_at=datetime.now(tz=timezone.utc),
            )

        except Exception as exc:
            logger.warning(f"RAG answer generation failed for query={query!r}: {exc}")
            return None  # Graceful degradation

    def _build_context(self, sources: list[dict[str, Any]]) -> str:
        parts = []
        for i, source in enumerate(sources, 1):
            title = source.get("title", "Untitled")
            url = source.get("url", "")
            content = source.get("description") or source.get("content", "")
            content = (content[:500] + "...") if len(content) > 500 else content
            parts.append(f"[{i}] {title}\nURL: {url}\n{content}")
        return "\n\n---\n\n".join(parts)

    def _build_prompt(self, query: str, context: str) -> str:
        return (
            f"Search query: {query}\n\n"
            f"Search results:\n\n{context}\n\n"
            f"Please provide a comprehensive answer to the search query based on these results."
        )

    def _parse_response(self, text: str) -> tuple[str, list[str]]:
        """Extract main answer and follow-up questions from the response."""
        follow_ups: list[str] = []
        answer = text

        # Look for follow-up questions section
        markers = ["Follow-up questions:", "You might also ask:", "Related questions:"]
        for marker in markers:
            if marker.lower() in text.lower():
                parts = text.lower().split(marker.lower())
                answer = text[:len(parts[0])].strip()
                rest = text[len(parts[0]) + len(marker):].strip()
                # Extract questions
                for line in rest.split("\n"):
                    line = line.strip().lstrip("-•123456789. ")
                    if line.endswith("?") and len(line) > 10:
                        follow_ups.append(line)
                break

        return answer.strip(), follow_ups[:3]

    def _estimate_confidence(
        self, answer: str, sources: list[dict[str, Any]]
    ) -> float:
        """Simple heuristic confidence score."""
        if not answer or len(answer) < 50:
            return 0.3
        if len(sources) >= 3 and len(answer) > 200:
            return 0.85
        if len(sources) >= 2:
            return 0.7
        return 0.5


class SummarizationService:
    """Summarize long documents or multi-document corpora."""

    def __init__(self) -> None:
        self._provider = get_ai_provider()

    async def summarize(
        self,
        text: str,
        *,
        max_length: int = 300,
        style: str = "concise",
    ) -> str:
        """Return a summary of the provided text."""
        style_instructions = {
            "concise": "Write a concise 2-3 sentence summary.",
            "detailed": "Write a detailed paragraph summary covering all main points.",
            "bullet": "Write a bullet-point summary with 5-7 key points.",
        }
        instruction = style_instructions.get(style, style_instructions["concise"])

        result = await self._provider.generate(
            messages=[
                ChatMessage(
                    role="system",
                    content=f"You are a text summarization assistant. {instruction}",
                ),
                ChatMessage(role="user", content=f"Summarize this text:\n\n{text[:6000]}"),
            ],
            max_tokens=max_length,
            temperature=0.1,
        )
        return result.text.strip()


class EntityExtractionService:
    """Extract named entities from text."""

    def __init__(self) -> None:
        self._provider = get_ai_provider()

    async def extract(self, text: str) -> dict[str, list[str]]:
        """Return a dict of entity type → list of entity strings."""
        result = await self._provider.generate(
            messages=[
                ChatMessage(
                    role="system",
                    content=(
                        "Extract named entities from the text. "
                        "Return JSON with keys: people, organizations, locations, dates, topics. "
                        "Each key maps to a list of strings. Return only valid JSON."
                    ),
                ),
                ChatMessage(role="user", content=text[:3000]),
            ],
            max_tokens=512,
            temperature=0.0,
        )
        import json
        try:
            return json.loads(result.text)
        except json.JSONDecodeError:
            return {}
