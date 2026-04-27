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
    created_at: datetime


class GenerateProductIn(BaseModel):
    niche_id: int
    type: str = "pdf"
    title: str
    target_audience: str = "общая аудитория"
    extra_instructions: str = ""
