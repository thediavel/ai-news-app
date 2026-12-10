"""Data models shared by the pipeline and the published JSON contract."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class RawItem(BaseModel):
    """One article as fetched from a source, before ranking."""

    title: str
    url: str
    source: str
    published_at: datetime
    description: str = ""
    image_url: Optional[str] = None
    source_weight: float = 1.0
    hn_points: int = 0
    hn_comments: int = 0
    ai_only_source: bool = False


class Candidate(RawItem):
    """A deduplicated story. `also_covered_by` lists other sources that ran it."""

    id: str
    also_covered_by: list[str] = Field(default_factory=list)
    heuristic_score: float = 0.0
    ai_score: Optional[float] = None
    summary: Optional[str] = None
    category: Optional[str] = None


# ---- Published contract (consumed by the iOS app) -------------------------

class NewsItem(BaseModel):
    id: str
    rank: int
    title: str
    summary: str
    url: str
    source: str
    published_at: datetime
    image_url: Optional[str] = None
    category: str
    also_covered_by: list[str] = Field(default_factory=list)


class DailyFeed(BaseModel):
    schema_version: int = 1
    date: str  # YYYY-MM-DD (UTC)
    generated_at: datetime
    ranking: str  # "ai" or "heuristic"
    items: list[NewsItem]
