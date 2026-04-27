"""Google News RSS adapter.

Public RSS endpoint, no API key required. Returns up to ~100 fresh items per
query. URL pattern:
    https://news.google.com/rss/search?q=<terms>&hl=<lang>&gl=<country>
"""

from __future__ import annotations

from urllib.parse import urlencode

from loguru import logger

from app.modules.news_adapters._common import http_get, parse_rfc2822, parse_rss, strip_html
from app.modules.news_scraper import NewsItem


class GoogleNewsRssAdapter:
    name = "google_news_rss"

    def __init__(self, *, lang: str = "en", country: str = "US") -> None:
        self.lang = lang
        self.country = country

    def fetch(self, niche_slug: str, keywords: list[str]) -> list[NewsItem]:
        if not keywords:
            keywords = [niche_slug]
        query = " OR ".join(f'"{kw}"' for kw in keywords if kw)
        if not query:
            return []
        params = urlencode({"q": query, "hl": self.lang, "gl": self.country, "ceid": f"{self.country}:{self.lang}"})
        url = f"https://news.google.com/rss/search?{params}"
        try:
            xml = http_get(url)
        except Exception as exc:  # noqa: BLE001
            logger.warning("google_news_rss fetch failed: {}", exc)
            return []
        items = []
        for raw in parse_rss(xml)[:25]:
            items.append(
                NewsItem(
                    title=strip_html(raw["title"]),
                    url=raw["url"],
                    source=raw["source"] or "Google News",
                    summary=strip_html(raw["description"]),
                    published_at=parse_rfc2822(raw["pub_date"]),
                    relevance_score=5,
                )
            )
        return items
