from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ArticleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    niche_id: int
    title: str
    slug: str = ""
    content: str
    meta_description: str = ""
    keywords: list[str] = []
    status: str
    platform: str
    platform_post_id: str = ""
    external_url: str = ""
    word_count: int
    provider: str
    model: str
    cover_url: str = ""
    quality_score: int = 0
    created_at: datetime


class GenerateArticleIn(BaseModel):
    niche_id: int
    topic: str
    keyword: str = ""
    target_word_count: int = 1500
    extra_instructions: str = ""
    generate_cover: bool = True


class ArticleAuditOut(BaseModel):
    """Quality audit response for /articles/{id}/audit."""

    article_id: int
    score: int
    word_count: int
    keyword_density: float
    has_meta_block: bool
    h2_count: int
    h3_count: int
    forbidden_hits: list[str]
    issues: list[str]
    meta_title: str = ""
    meta_description: str = ""
    meta_slug: str = ""
    meta_keywords: list[str] = []


class PublishIn(BaseModel):
    platform: str = "dry_run"


class PublishResultOut(BaseModel):
    success: bool
    platform: str
    external_id: str = ""
    url: str = ""
    error: str = ""
    needs_manual_review: bool = False
