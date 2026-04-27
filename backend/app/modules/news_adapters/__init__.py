"""Built-in NewsScraper adapters.

Each adapter is independently configurable via env / niche style_config and
returns plain ``NewsItem`` objects. The orchestrator in ``news_scraper`` is
agnostic to which ones are enabled.
"""

from __future__ import annotations

from app.core.config import settings
from app.modules.news_adapters.google_news_rss import GoogleNewsRssAdapter
from app.modules.news_adapters.newsapi import NewsApiAdapter
from app.modules.news_adapters.reddit import RedditAdapter
from app.modules.news_adapters.rss import RssFeedAdapter


def build_default_adapters() -> list:
    adapters: list = [GoogleNewsRssAdapter(), RssFeedAdapter()]
    if settings.newsapi_key:
        adapters.append(NewsApiAdapter())
    adapters.append(RedditAdapter())
    return adapters


__all__ = [
    "GoogleNewsRssAdapter",
    "NewsApiAdapter",
    "RedditAdapter",
    "RssFeedAdapter",
    "build_default_adapters",
]
