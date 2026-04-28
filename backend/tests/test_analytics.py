"""Tests for /analytics aggregation endpoint."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes.analytics import router as analytics_router
from app.db.base import Base
from app.db.session import get_db
from app.models import register_all_models
from app.models.article import Article
from app.models.news import News
from app.models.niche import Niche
from app.models.product import Product


@pytest.fixture()
def client():
    register_all_models()
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    app = FastAPI()
    app.include_router(analytics_router, prefix="/analytics")

    def override_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db

    # seed: 2 niches, 3 articles in niche 1 (scores 90, 70, 50), 1 article in niche 2 (score 0).
    with SessionLocal() as db:
        db.add_all([
            Niche(slug="crypto", name="Crypto"),
            Niche(slug="business", name="Business"),
        ])
        db.commit()
        crypto = db.query(Niche).filter_by(slug="crypto").one()
        biz = db.query(Niche).filter_by(slug="business").one()
        now = datetime.now(UTC)
        db.add_all([
            Article(niche_id=crypto.id, title="A1", content="x", status="draft",
                    word_count=1500, quality_score=90, created_at=now),
            Article(niche_id=crypto.id, title="A2", content="x", status="published",
                    word_count=1500, quality_score=70, created_at=now),
            Article(niche_id=crypto.id, title="A3", content="x", status="draft",
                    word_count=1500, quality_score=50, created_at=now),
            Article(niche_id=biz.id, title="B1", content="x", status="draft",
                    word_count=1500, quality_score=0, created_at=now),
            Product(niche_id=crypto.id, type="checklist", title="P1", description="",
                    files=[], status="draft", created_at=now),
            News(niche_id=crypto.id, title="N1", url="http://x", source="src", created_at=now),
        ])
        db.commit()

    return TestClient(app)


def test_analytics_totals(client) -> None:
    resp = client.get("/analytics")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["totals"]["articles"] == 4
    assert data["totals"]["products"] == 1
    assert data["totals"]["news"] == 1
    # Avg of 90, 70, 50 (zero excluded) = 70.0
    assert data["totals"]["avg_quality_score"] == 70.0


def test_analytics_by_niche(client) -> None:
    data = client.get("/analytics").json()
    by_niche = {n["niche_name"]: n for n in data["by_niche"]}
    assert by_niche["Crypto"]["articles"] == 3
    assert by_niche["Crypto"]["products"] == 1
    assert by_niche["Crypto"]["news"] == 1
    assert by_niche["Crypto"]["avg_score"] == 70.0
    assert by_niche["Business"]["articles"] == 1
    # Business article has score 0 → excluded from avg, so it's 0.
    assert by_niche["Business"]["avg_score"] == 0.0


def test_analytics_quality_buckets(client) -> None:
    data = client.get("/analytics").json()
    buckets = {b["bucket"]: b["count"] for b in data["quality_distribution"]}
    assert buckets["80-100"] == 1  # the 90-score article
    assert buckets["60-79"] == 1  # the 70-score article
    assert buckets["40-59"] == 1  # the 50-score article


def test_analytics_status_breakdown(client) -> None:
    data = client.get("/analytics").json()
    article_statuses = {s["status"]: s["count"] for s in data["article_status"]}
    assert article_statuses.get("draft", 0) == 3
    assert article_statuses.get("published", 0) == 1


def test_analytics_empty_db_returns_zeros() -> None:
    register_all_models()
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    app = FastAPI()
    app.include_router(analytics_router, prefix="/analytics")

    def override_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    c = TestClient(app)
    data = c.get("/analytics").json()
    assert data["totals"]["articles"] == 0
    assert data["by_niche"] == []
    assert data["last_30d"] == []
