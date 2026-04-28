"""Aggregated analytics for the dashboard.

Computed on read (cheap on small datasets, fine for MVP). For production scale
we'd materialise this into the analytics table via the daily scheduler job."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.article import Article
from app.models.news import News
from app.models.niche import Niche
from app.models.product import Product

router = APIRouter()


class NicheStat(BaseModel):
    niche_id: int
    niche_name: str
    articles: int
    avg_score: float
    products: int
    news: int


class StatusCount(BaseModel):
    status: str
    count: int


class QualityBucket(BaseModel):
    """Histogram buckets for article quality scores."""

    bucket: str  # "0-39" | "40-59" | "60-79" | "80-100"
    count: int


class TimeseriesPoint(BaseModel):
    date: str  # YYYY-MM-DD
    articles: int
    products: int


class AnalyticsOut(BaseModel):
    totals: dict
    by_niche: list[NicheStat]
    article_status: list[StatusCount]
    product_status: list[StatusCount]
    quality_distribution: list[QualityBucket]
    last_30d: list[TimeseriesPoint]


@router.get("", response_model=AnalyticsOut)
def get_analytics(db: Session = Depends(get_db)) -> AnalyticsOut:
    total_articles = db.query(func.count(Article.id)).scalar() or 0
    total_products = db.query(func.count(Product.id)).scalar() or 0
    total_news = db.query(func.count(News.id)).scalar() or 0
    avg_score_row = db.query(func.avg(Article.quality_score)).filter(Article.quality_score > 0).scalar()
    avg_score = float(avg_score_row) if avg_score_row else 0.0

    by_niche: list[NicheStat] = []
    for niche in db.query(Niche).order_by(Niche.id).all():
        a_count = db.query(func.count(Article.id)).filter(Article.niche_id == niche.id).scalar() or 0
        p_count = db.query(func.count(Product.id)).filter(Product.niche_id == niche.id).scalar() or 0
        n_count = db.query(func.count(News.id)).filter(News.niche_id == niche.id).scalar() or 0
        avg_row = (
            db.query(func.avg(Article.quality_score))
            .filter(Article.niche_id == niche.id, Article.quality_score > 0)
            .scalar()
        )
        by_niche.append(
            NicheStat(
                niche_id=niche.id,
                niche_name=niche.name,
                articles=a_count,
                avg_score=float(avg_row) if avg_row else 0.0,
                products=p_count,
                news=n_count,
            )
        )

    article_status = [
        StatusCount(status=row[0] or "unknown", count=row[1])
        for row in db.query(Article.status, func.count(Article.id)).group_by(Article.status).all()
    ]
    product_status = [
        StatusCount(status=row[0] or "unknown", count=row[1])
        for row in db.query(Product.status, func.count(Product.id)).group_by(Product.status).all()
    ]

    buckets = [("0-39", 0, 39), ("40-59", 40, 59), ("60-79", 60, 79), ("80-100", 80, 100)]
    quality_distribution = []
    for label, lo, hi in buckets:
        count = (
            db.query(func.count(Article.id))
            .filter(Article.quality_score >= lo, Article.quality_score <= hi, Article.quality_score > 0)
            .scalar()
            or 0
        )
        quality_distribution.append(QualityBucket(bucket=label, count=count))

    cutoff = datetime.now(UTC) - timedelta(days=30)
    by_day: dict[str, dict[str, int]] = {}
    for art in db.query(Article).filter(Article.created_at >= cutoff).all():
        key = art.created_at.date().isoformat()
        by_day.setdefault(key, {"articles": 0, "products": 0})["articles"] += 1
    for prod in db.query(Product).filter(Product.created_at >= cutoff).all():
        key = prod.created_at.date().isoformat()
        by_day.setdefault(key, {"articles": 0, "products": 0})["products"] += 1
    last_30d = [
        TimeseriesPoint(date=k, articles=v["articles"], products=v["products"])
        for k, v in sorted(by_day.items())
    ]

    return AnalyticsOut(
        totals={
            "articles": total_articles,
            "products": total_products,
            "news": total_news,
            "avg_quality_score": round(avg_score, 1),
        },
        by_niche=by_niche,
        article_status=article_status,
        product_status=product_status,
        quality_distribution=quality_distribution,
        last_30d=last_30d,
    )
