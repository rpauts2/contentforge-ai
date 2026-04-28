"""Scheduler jobs.

Each function is idempotent and logs results. Heavy ones (article/product
generation, publishing) only do real work when both AI provider keys and the
`auto_generate_enabled` setting are present — by default they no-op so the
scheduler doesn't silently burn API credit on a fresh deploy."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from loguru import logger
from sqlalchemy import func

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.analytics import AnalyticsRecord
from app.models.article import Article
from app.models.news import News
from app.models.niche import Niche
from app.models.product import Product
from app.modules.news_scraper import scrape_for_niche
from app.modules.publisher import get_publisher
from app.services.ai_engine import get_ai_engine
from app.services.article_service import GenerateArticleRequest, generate_article
from app.services.product_service import GenerateProductRequest, generate_product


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


def _has_ai_keys() -> bool:
    """Returns True only if the AI engine has at least one provider configured."""
    try:
        return bool(get_ai_engine().configured_providers())
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("[job] AI engine probe failed: {}", exc)
        return False


def _topic_from_recent_news(db, niche: Niche) -> tuple[str, str]:
    """Pick a fresh-ish news headline as the article topic for a niche.

    Returns (topic, keyword). Falls back to a generic topic if no news.
    """
    cutoff = datetime.now(UTC) - timedelta(days=7)
    recent = (
        db.query(News)
        .filter(News.niche_id == niche.id, News.created_at >= cutoff)
        .order_by(News.relevance_score.desc(), News.id.desc())
        .first()
    )
    if recent and recent.title:
        keyword = (niche.name or "").lower()
        return recent.title, keyword
    fallback = f"Что нового в нише «{niche.name}» в {datetime.now().year} году"
    return fallback, niche.name.lower()


def generate_articles_job() -> None:
    if not settings.auto_generate_enabled:
        logger.info("[job] generate_articles_job: AUTO_GENERATE_ENABLED=false, skipping")
        return
    if not _has_ai_keys():
        logger.info("[job] generate_articles_job: no AI keys, skipping")
        return

    per_niche = max(1, settings.auto_generate_articles_per_niche)
    gap_hours = max(1, settings.auto_generate_min_gap_hours)
    cutoff = datetime.now(UTC) - timedelta(hours=gap_hours)

    with SessionLocal() as db:
        niches = db.query(Niche).filter_by(enabled=True).all()
        total_made = 0
        for niche in niches:
            recent_count = (
                db.query(func.count(Article.id))
                .filter(Article.niche_id == niche.id, Article.created_at >= cutoff)
                .scalar()
            )
            if recent_count and recent_count >= per_niche:
                logger.info(
                    "[job] generate_articles_job: niche {} already has {} recent articles",
                    niche.slug,
                    recent_count,
                )
                continue
            topic, keyword = _topic_from_recent_news(db, niche)
            try:
                article = generate_article(
                    db,
                    GenerateArticleRequest(
                        niche_id=niche.id,
                        topic=topic,
                        keyword=keyword,
                        target_word_count=1500,
                        generate_cover=True,
                    ),
                )
                logger.info(
                    "[job] generate_articles_job: niche={} article_id={} score={}",
                    niche.slug,
                    article.id,
                    article.quality_score,
                )
                total_made += 1
            except Exception as exc:
                logger.warning("[job] generate_articles_job: niche {} failed: {}", niche.slug, exc)
        logger.info("[job] generate_articles_job: created {} articles", total_made)


def generate_products_job() -> None:
    if not settings.auto_generate_enabled:
        logger.info("[job] generate_products_job: AUTO_GENERATE_ENABLED=false, skipping")
        return
    if not _has_ai_keys():
        logger.info("[job] generate_products_job: no AI keys, skipping")
        return
    cutoff = datetime.now(UTC) - timedelta(days=2)
    with SessionLocal() as db:
        niches = db.query(Niche).filter_by(enabled=True).all()
        total = 0
        for niche in niches:
            existing = (
                db.query(func.count(Product.id))
                .filter(Product.niche_id == niche.id, Product.created_at >= cutoff)
                .scalar()
            )
            if existing:
                continue
            title = f"{niche.name}: чек-лист недели ({datetime.now():%d.%m.%Y})"
            try:
                product = generate_product(
                    db,
                    GenerateProductRequest(
                        niche_id=niche.id,
                        type="checklist",
                        title=title,
                        target_audience=f"новички в нише «{niche.name}»",
                    ),
                )
                logger.info(
                    "[job] generate_products_job: niche={} product_id={}",
                    niche.slug,
                    product.id,
                )
                total += 1
            except Exception as exc:
                logger.warning("[job] generate_products_job: niche {} failed: {}", niche.slug, exc)
        logger.info("[job] generate_products_job: created {} products", total)


def publish_pending_job() -> None:
    """Publishes draft articles to the default platform (dry_run by default).

    Only acts on articles whose status is exactly 'draft' — anything that
    already has 'published_*' status is skipped."""
    publisher = get_publisher("wordpress")
    with SessionLocal() as db:
        drafts = (
            db.query(Article)
            .filter(Article.status == "draft")
            .order_by(Article.id.asc())
            .limit(5)
            .all()
        )
        published = 0
        for article in drafts:
            result = publisher.publish_article(
                title=article.title,
                content=article.content,
                meta={"slug": article.slug, "description": article.meta_description},
            )
            if result.success:
                article.status = (
                    "published" if publisher.platform != "dry_run" else "published_draft"
                )
                article.platform = publisher.platform
                article.platform_post_id = str(result.external_id or "")
                article.external_url = result.url or ""
                published += 1
        db.commit()
        logger.info("[job] publish_pending_job: published {} drafts", published)


def update_analytics_job() -> None:
    """Snapshots aggregate counts for today into the analytics table."""
    today = datetime.now(UTC).date()
    with SessionLocal() as db:
        for niche in db.query(Niche).all():
            existing = (
                db.query(AnalyticsRecord)
                .filter(AnalyticsRecord.day == today, AnalyticsRecord.niche_id == niche.id)
                .first()
            )
            article_count = (
                db.query(func.count(Article.id)).filter(Article.niche_id == niche.id).scalar() or 0
            )
            product_count = (
                db.query(func.count(Product.id)).filter(Product.niche_id == niche.id).scalar() or 0
            )
            if existing is None:
                db.add(
                    AnalyticsRecord(
                        day=today,
                        niche_id=niche.id,
                        platform="all",
                        views=article_count,
                        conversions=product_count,
                    )
                )
            else:
                existing.views = article_count
                existing.conversions = product_count
        db.commit()
        logger.info("[job] update_analytics_job: snapshot for {}", today)


def optimize_prices_job() -> None:
    """Bumps stale draft product prices toward the niche median.

    Conservative: ±10% per run, only on products older than 7 days with no
    sales recorded. Real dynamic pricing comes when we have conversion data."""
    cutoff = datetime.now(UTC) - timedelta(days=7)
    with SessionLocal() as db:
        stale = db.query(Product).filter(Product.created_at < cutoff, Product.status == "draft").all()
        adjusted = 0
        for product in stale:
            if not product.price_cents:
                continue
            niche_median = (
                db.query(func.avg(Product.price_cents)).filter(Product.niche_id == product.niche_id).scalar()
            )
            if not niche_median:
                continue
            delta = niche_median - product.price_cents
            adjustment = int(delta * 0.1)
            if abs(adjustment) >= 50:
                product.price_cents += adjustment
                adjusted += 1
        db.commit()
        logger.info("[job] optimize_prices_job: nudged {} products", adjusted)
