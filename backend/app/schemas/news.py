from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NewsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    niche_id: int
    title: str
    url: str
    source: str
    summary: str
    relevance_score: int
    published_at: datetime | None
    created_at: datetime


class NewsScrapeRequest(BaseModel):
    niche_id: int | None = None  # None = all enabled niches
    keywords: list[str] = []
