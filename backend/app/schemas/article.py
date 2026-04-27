from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ArticleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    niche_id: int
    title: str
    content: str
    status: str
    platform: str
    platform_post_id: str = ""
    external_url: str = ""
    word_count: int
    provider: str
    model: str
    created_at: datetime


class GenerateArticleIn(BaseModel):
    niche_id: int
    topic: str
    keyword: str = ""
    target_word_count: int = 1500
    extra_instructions: str = ""


class PublishIn(BaseModel):
    platform: str = "dry_run"


class PublishResultOut(BaseModel):
    success: bool
    platform: str
    external_id: str = ""
    url: str = ""
    error: str = ""
    needs_manual_review: bool = False
