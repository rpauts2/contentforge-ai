"""Generic RSS adapter — feeds list comes from niche.style_config['rss_feeds']."""

from __future__ import annotations

from loguru import logger

from app.db.session import SessionLocal
from app.models.niche import Niche
from app.modules.news_adapters._common import http_get, parse_rfc2822, parse_rss, strip_html
from app.modules.news_scraper import NewsItem


class RssFeedAdapter:
    name = "rss"

    def fetch(self, niche_slug: str, keywords: list[str]) -> list[NewsItem]:
        feeds = self._feeds_for(niche_slug)
        if not feeds:
            return []
        out: list[NewsItem] = []
        for feed_url in feeds:
            try:
                xml = http_get(feed_url)
            except Exception as exc:  # noqa: BLE001
                logger.warning("rss fetch {} failed: {}", feed_url, exc)
                continue
            for raw in parse_rss(xml)[:15]:
                out.append(
                    NewsItem(
                        title=strip_html(raw["title"]),
                        url=raw["url"],
                        source=raw["source"] or feed_url,
                        summary=strip_html(raw["description"]),
                        published_at=parse_rfc2822(raw["pub_date"]),
                        relevance_score=4,
                    )
                )
        return out

    @staticmethod
    def _feeds_for(niche_slug: str) -> list[str]:
        with SessionLocal() as db:
            niche = db.query(Niche).filter_by(slug=niche_slug).first()
            if not niche or not niche.style_config:
                return []
            feeds = niche.style_config.get("rss_feeds") or []
            return [str(f) for f in feeds if f]
