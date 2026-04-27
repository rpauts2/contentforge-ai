"""NewsScraper — orchestrator over per-source adapters.

Adapters live in ``app.modules.news_adapters``. The orchestrator is agnostic to
how each one fetches data — every adapter just exposes ``fetch(niche_slug,
keywords) -> list[NewsItem]``.

Dedup: items with the same URL are folded; the highest-scoring source wins.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from loguru import logger


@dataclass
class NewsItem:
    title: str
    url: str
    source: str
    summary: str = ""
    published_at: datetime | None = None
    facts: list[str] | None = None
    relevance_score: int = 0


class NewsAdapter(Protocol):
    name: str

    def fetch(self, niche_slug: str, keywords: list[str]) -> list[NewsItem]: ...


def _adapters() -> list[NewsAdapter]:
    # Lazy import keeps news_adapters free to import this module for NewsItem.
    from app.modules.news_adapters import build_default_adapters

    return build_default_adapters()


def scrape_for_niche(niche_slug: str, keywords: list[str]) -> list[NewsItem]:
    adapters = _adapters()
    if not adapters:
        return []
    seen: dict[str, NewsItem] = {}
    for adapter in adapters:
        try:
            for item in adapter.fetch(niche_slug, keywords):
                if not item.url:
                    continue
                existing = seen.get(item.url)
                if existing is None or item.relevance_score > existing.relevance_score:
                    seen[item.url] = item
        except Exception as exc:  # noqa: BLE001
            logger.warning("news adapter {} crashed: {}", adapter.name, exc)
    items = list(seen.values())
    items.sort(
        key=lambda it: (it.relevance_score, it.published_at or datetime.min.replace(tzinfo=UTC)),
        reverse=True,
    )
    return items
