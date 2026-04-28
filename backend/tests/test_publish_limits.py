"""Tests for per-platform daily publish rate-limiter."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.base import Base
from app.models import register_all_models
from app.models.publish_log import PublishLog
from app.modules import publish_limits


@pytest.fixture()
def db() -> Session:
    register_all_models()
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return SessionLocal()


def _seed(db: Session, platform: str, n: int, *, success: bool = True, hours_ago: float = 0.5) -> None:
    for _ in range(n):
        db.add(
            PublishLog(
                platform=platform,
                subject_type="article",
                subject_id=1,
                success=success,
                created_at=datetime.utcnow() - timedelta(hours=hours_ago),
            )
        )
    db.commit()


def test_dry_run_never_blocked(db: Session) -> None:
    decision = publish_limits.check(db, "dry_run")
    assert decision.allowed is True


def test_vk_default_cap_is_five(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "publish_daily_caps", {})
    _seed(db, "vk", 4)
    assert publish_limits.check(db, "vk").allowed is True
    _seed(db, "vk", 1)
    decision = publish_limits.check(db, "vk")
    assert decision.allowed is False
    assert decision.used_today == 5
    assert "5" in decision.reason


def test_settings_override_raises_cap(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "publish_daily_caps", {"vk": 100})
    _seed(db, "vk", 50)
    assert publish_limits.check(db, "vk").allowed is True


def test_cap_zero_disables_channel(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "publish_daily_caps", {"telegraph": 0})
    decision = publish_limits.check(db, "telegraph")
    assert decision.allowed is False
    assert "disabled" in decision.reason.lower()


def test_failed_attempts_dont_count(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "publish_daily_caps", {"vk": 3})
    # 10 failed attempts should not saturate the quota
    _seed(db, "vk", 10, success=False)
    assert publish_limits.check(db, "vk").allowed is True


def test_old_records_expire_after_24h(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "publish_daily_caps", {"vk": 2})
    _seed(db, "vk", 5, hours_ago=25)  # older than the 24h window
    assert publish_limits.check(db, "vk").allowed is True


def test_record_writes_audit_row(db: Session) -> None:
    publish_limits.record(
        db,
        platform="telegraph",
        subject_type="article",
        subject_id=42,
        success=True,
    )
    db.commit()
    rows = db.query(PublishLog).filter_by(platform="telegraph").all()
    assert len(rows) == 1
    assert rows[0].subject_id == 42
    assert rows[0].success is True
