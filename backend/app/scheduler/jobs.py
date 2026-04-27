"""Scheduler jobs.

Каждая функция намеренно идемпотентна и логирует результат. Реальная логика
будет наращиваться по мере подключения адаптеров (NewsScraper, Publisher и т.д.).
"""

from __future__ import annotations

from loguru import logger

from app.db.session import SessionLocal
from app.models.news import News
from app.models.niche import Niche
from app.modules.news_scraper import scrape_for_niche


def scrape_news_job() -> None:
    logger.info("[job] scrape_news_job: start")
    with SessionLocal() as db:
        niches = db.query(Niche).filter_by(enabled=True).all()
        total = 0
        for niche in niches:
            items = scrape_for_niche(niche.slug, [])
            for item in items:
                db.add(
                    News(
                        niche_id=niche.id,
                        title=item.title,
                        url=item.url,
                        source=item.source,
                        summary=item.summary,
                        published_at=item.published_at,
                        relevance_score=item.relevance_score,
                        facts=item.facts or [],
                    )
                )
                total += 1
            db.commit()
        logger.info("[job] scrape_news_job: stored {} items across {} niches", total, len(niches))


def generate_articles_job() -> None:
    logger.info("[job] generate_articles_job: stub — реальная авто-генерация подключается позже")


def generate_products_job() -> None:
    logger.info("[job] generate_products_job: stub")


def publish_pending_job() -> None:
    logger.info("[job] publish_pending_job: stub")


def update_analytics_job() -> None:
    logger.info("[job] update_analytics_job: stub")


def optimize_prices_job() -> None:
    logger.info("[job] optimize_prices_job: stub")
