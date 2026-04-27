from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    niche_id: int
    type: str
    title: str
    description: str
    files: list
    cover_url: str
    status: str
    platform: str = ""
    etsy_listing_id: str = ""
    external_url: str = ""
    created_at: datetime


class GenerateProductIn(BaseModel):
    niche_id: int
    type: str = "pdf"
    title: str
    target_audience: str = "общая аудитория"
    extra_instructions: str = ""


class PublishProductIn(BaseModel):
    platform: str = "dry_run"
    price_usd: float = 5.0
    tags: list[str] = []


class PublishProductResultOut(BaseModel):
    success: bool
    platform: str
    external_id: str = ""
    url: str = ""
    error: str = ""
    needs_manual_review: bool = False
