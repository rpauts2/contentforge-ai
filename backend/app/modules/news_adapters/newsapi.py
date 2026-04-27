"""NewsAPI.org adapter — requires NEWSAPI_KEY in env."""

from __future__ import annotations

import json
from urllib.parse import urlencode

from loguru import logger

from app.core.config import settings
from app.modules.news_adapters._common import http_get
from app.modules.news_scraper import NewsItem


class NewsApiAdapter:
    name = "newsapi"

    def fetch(self, niche_slug: str, keywords: list[str]) -> list[NewsItem]:
        if not settings.newsapi_key:
            return []
        if not keywords:
            keywords = [niche_slug]
        query = " OR ".join(f'"{kw}"' for kw in keywords if kw)
        if not query:
            return []
        params = urlencode(
            {"q": query, "language": "en", "sortBy": "publishedAt", "pageSize": 20}
        )
        url = f"https://newsapi.org/v2/everything?{params}"
        try:
            body = http_get(url, headers={"X-Api-Key": settings.newsapi_key})
            data = json.loads(body)
        except Exception as exc:  # noqa: BLE001
            logger.warning("newsapi fetch failed: {}", exc)
            return []
        out: list[NewsItem] = []
        for art in data.get("articles", []) or []:
            out.append(
                NewsItem(
                    title=art.get("title", ""),
                    url=art.get("url", ""),
                    source=(art.get("source") or {}).get("name") or "NewsAPI",
                    summary=art.get("description") or "",
                    published_at=None,  # NewsAPI returns ISO strings; parsed elsewhere if needed
                    relevance_score=6,
                )
            )
        return out
