"""Reddit adapter — uses public ``.json`` endpoints, no auth required for read.

Subreddits configurable via niche.style_config['subreddits'].
Falls back to a sane default per niche slug.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from loguru import logger

from app.db.session import SessionLocal
from app.models.niche import Niche
from app.modules.news_adapters._common import http_get
from app.modules.news_scraper import NewsItem

DEFAULT_SUBREDDITS = {
    "crypto": ["CryptoCurrency", "CryptoMarkets"],
    "business": ["startups", "Entrepreneur"],
    "health": ["Nutrition", "fitness"],
}


class RedditAdapter:
    name = "reddit"

    def fetch(self, niche_slug: str, keywords: list[str]) -> list[NewsItem]:
        subs = self._subs_for(niche_slug)
        if not subs:
            return []
        out: list[NewsItem] = []
        for sub in subs:
            url = f"https://www.reddit.com/r/{sub}/top.json?t=day&limit=10"
            try:
                body = http_get(url, headers={"Accept": "application/json"})
                data = json.loads(body)
            except Exception as exc:  # noqa: BLE001
                logger.warning("reddit r/{} fetch failed: {}", sub, exc)
                continue
            for child in (data.get("data", {}) or {}).get("children", []):
                post = child.get("data", {}) or {}
                if post.get("over_18"):
                    continue
                created = post.get("created_utc")
                published_at = (
                    datetime.fromtimestamp(float(created), tz=UTC) if created else None
                )
                out.append(
                    NewsItem(
                        title=post.get("title", ""),
                        url=f"https://www.reddit.com{post.get('permalink', '')}",
                        source=f"r/{sub}",
                        summary=post.get("selftext", "")[:500],
                        published_at=published_at,
                        relevance_score=3 + min(int(post.get("score", 0) // 1000), 5),
                    )
                )
        return out

    @staticmethod
    def _subs_for(niche_slug: str) -> list[str]:
        with SessionLocal() as db:
            niche = db.query(Niche).filter_by(slug=niche_slug).first()
            if niche and niche.style_config and niche.style_config.get("subreddits"):
                return [str(s) for s in niche.style_config["subreddits"]]
        return DEFAULT_SUBREDDITS.get(niche_slug, [])
