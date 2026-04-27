from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class NicheRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    voice: str
    references: str
    style_config: dict
    enabled: bool


class NicheCreate(BaseModel):
    slug: str
    name: str
    voice: str = ""
    references: str = ""
    style_config: dict = {}
    enabled: bool = True
