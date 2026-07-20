"""
Ranking signals model — stores per-page ranking factor history.
"""
from __future__ import annotations

import uuid
from datetime import datetime


from typing import Optional
from pydantic import BaseModel, Field

class Base(BaseModel):
    pass
from app.models.base import TimestampMixin, UUIDMixin


class RankingSignal(Base, UUIDMixin, TimestampMixin):
    """
    Per-page ranking signals used by the weighted ranking formula.
    Stored separately so they can be updated independently of page content.
    """



    page_id: uuid.UUID
    signal_name: str

    # e.g. "page_rank" | "ctr" | "freshness" | "domain_authority" | "mobile_friendly"
    signal_value: float
    weight: float
    source: str

    computed_at: datetime | None


    # Relationships
    page: Optional["Page"] = None  # type: ignore[name-defined]

    def __repr__(self) -> str:
        return f"<RankingSignal page={self.page_id} signal={self.signal_name!r} value={self.signal_value:.3f}>"
