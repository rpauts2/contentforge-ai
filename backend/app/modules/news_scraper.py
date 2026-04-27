"""NewsScraper — скелет.

Финальная версия должна агрегировать:
- Google News API
- NewsAPI.org
- RSS-ленты по нишам
- Twitter/X API
- Reddit API

В этом MVP мы сохраняем единый интерфейс ``scrape_for_niche`` и
заглушку, которая возвращает пустой список. Реальные адаптеры
(GoogleNewsAdapter, NewsApiAdapter и т.д.) подключаются в следующих
итерациях через регистрацию в ``ADAPTERS``.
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


ADAPTERS: list[NewsAdapter] = []


def scrape_for_niche(niche_slug: str, keywords: list[str]) -> list[NewsItem]:
    """Aggregate news for a niche across all configured adapters."""
    if not ADAPTERS:
        logger.info("news_scraper: no adapters configured, returning empty result")
        return []
    items: list[NewsItem] = []
    for adapter in ADAPTERS:
        try:
            items.extend(adapter.fetch(niche_slug, keywords))
        except Exception as exc:  # noqa: BLE001
            logger.warning("news_scraper adapter {} failed: {}", adapter.name, exc)
    items.sort(key=lambda it: (it.relevance_score, it.published_at or datetime.min.replace(tzinfo=UTC)), reverse=True)
    return items
