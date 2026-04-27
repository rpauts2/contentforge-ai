from __future__ import annotations

import httpx

from bot.config import bot_settings


class BackendClient:
    """Thin async wrapper over the FastAPI backend.

    Keeps a single Authorization header (the admin token) so write endpoints
    work even when the backend has ADMIN_API_TOKEN set."""

    def __init__(self, base_url: str | None = None, admin_token: str | None = None) -> None:
        self.base_url = base_url or bot_settings.backend_url
        self.admin_token = (admin_token if admin_token is not None else bot_settings.admin_api_token).strip()

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.admin_token}"} if self.admin_token else {}

    async def _get(self, path: str, **params) -> dict | list:
        async with httpx.AsyncClient(base_url=self.base_url, timeout=30) as c:
            r = await c.get(path, params=params or None, headers=self._headers())
            r.raise_for_status()
            return r.json()

    async def _post(self, path: str, payload: dict | None = None, *, timeout: float = 120) -> dict:
        async with httpx.AsyncClient(base_url=self.base_url, timeout=timeout) as c:
            r = await c.post(path, json=payload or {}, headers=self._headers())
            r.raise_for_status()
            return r.json()

    # ── Reads ───────────────────────────────────────────────────────────────
    async def list_niches(self) -> list[dict]:
        return await self._get("/niches")  # type: ignore[return-value]

    async def list_articles(self, limit: int = 10) -> list[dict]:
        return await self._get("/articles", limit=limit)  # type: ignore[return-value]

    async def list_products(self, limit: int = 10) -> list[dict]:
        return await self._get("/products", limit=limit)  # type: ignore[return-value]

    async def list_news(self, limit: int = 10) -> list[dict]:
        return await self._get("/news", limit=limit)  # type: ignore[return-value]

    async def system_info(self) -> dict:
        return await self._get("/system/info")  # type: ignore[return-value]

    async def article_audit(self, article_id: int) -> dict:
        return await self._get(f"/articles/{article_id}/audit")  # type: ignore[return-value]

    # ── Writes ──────────────────────────────────────────────────────────────
    async def generate_article(
        self,
        *,
        niche_id: int,
        topic: str,
        keyword: str = "",
        target_word_count: int = 1500,
        generate_cover: bool = True,
    ) -> dict:
        return await self._post(
            "/articles/generate",
            {
                "niche_id": niche_id,
                "topic": topic,
                "keyword": keyword,
                "target_word_count": target_word_count,
                "generate_cover": generate_cover,
            },
            timeout=240,
        )

    async def generate_product(
        self,
        *,
        niche_id: int,
        product_type: str,
        title: str,
        target_audience: str = "",
    ) -> dict:
        return await self._post(
            "/products/generate",
            {
                "niche_id": niche_id,
                "type": product_type,
                "title": title,
                "target_audience": target_audience or "общая аудитория",
            },
            timeout=240,
        )

    async def scrape_news(self) -> dict:
        return await self._post("/news/scrape", timeout=180)
