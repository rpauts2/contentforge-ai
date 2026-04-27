from __future__ import annotations

import httpx

from bot.config import bot_settings


class BackendClient:
    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = base_url or bot_settings.backend_url

    async def list_niches(self) -> list[dict]:
        async with httpx.AsyncClient(base_url=self.base_url, timeout=15) as c:
            r = await c.get("/niches")
            r.raise_for_status()
            return r.json()

    async def list_articles(self, limit: int = 5) -> list[dict]:
        async with httpx.AsyncClient(base_url=self.base_url, timeout=15) as c:
            r = await c.get("/articles", params={"limit": limit})
            r.raise_for_status()
            return r.json()

    async def list_products(self, limit: int = 5) -> list[dict]:
        async with httpx.AsyncClient(base_url=self.base_url, timeout=15) as c:
            r = await c.get("/products", params={"limit": limit})
            r.raise_for_status()
            return r.json()

    async def system_info(self) -> dict:
        async with httpx.AsyncClient(base_url=self.base_url, timeout=15) as c:
            r = await c.get("/system/info")
            r.raise_for_status()
            return r.json()
