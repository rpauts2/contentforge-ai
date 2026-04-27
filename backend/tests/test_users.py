"""Tests for /auth/* endpoints (register/login/logout/me) + plan gating helpers.

Uses an in-memory SQLite DB to avoid Postgres dependency in CI.
"""

from __future__ import annotations

from datetime import UTC

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_optional_user
from app.api.routes.articles import _enforce_quota, _plan_mode_override
from app.api.routes.auth_users import router as auth_router
from app.core import config
from app.core.security import hash_password, new_session_token, session_expiry, verify_password
from app.db.base import Base
from app.db.session import get_db
from app.models import register_all_models
from app.models.user import User, UserSession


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
    app.include_router(auth_router, prefix="/auth")

    def override_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    return TestClient(app), SessionLocal


def test_security_password_roundtrip() -> None:
    h = hash_password("hunter2-very-strong")
    assert verify_password("hunter2-very-strong", h) is True
    assert verify_password("wrong", h) is False
    assert verify_password("anything", "") is False


def test_security_token_uniqueness() -> None:
    a, b = new_session_token(), new_session_token()
    assert a != b
    assert len(a) >= 32


def test_register_login_me_logout(client) -> None:
    c, _ = client
    r = c.post("/auth/register", json={"email": "alice@example.com", "password": "supersecret"})
    assert r.status_code == 201, r.text
    body = r.json()
    token = body["token"]
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["plan"] == "free"

    me = c.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    me_anon = c.get("/auth/me")
    assert me_anon.status_code == 401

    me_bad = c.get("/auth/me", headers={"Authorization": "Bearer garbage"})
    assert me_bad.status_code == 401

    logout = c.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout.status_code == 204
    me_after = c.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_after.status_code == 401


def test_register_duplicate_email_conflict(client) -> None:
    c, _ = client
    c.post("/auth/register", json={"email": "bob@example.com", "password": "pass1234"})
    r = c.post("/auth/register", json={"email": "bob@example.com", "password": "pass1234"})
    assert r.status_code == 409


def test_login_wrong_password(client) -> None:
    c, _ = client
    c.post("/auth/register", json={"email": "carol@example.com", "password": "pass1234"})
    r = c.post("/auth/login", json={"email": "carol@example.com", "password": "wrong"})
    assert r.status_code == 401


def test_get_optional_user_returns_none_for_anon(client) -> None:
    c, SessionLocal = client
    db = SessionLocal()
    try:
        u = get_optional_user(authorization=None, db=db)
        assert u is None
        u2 = get_optional_user(authorization="Bearer nope", db=db)
        assert u2 is None
    finally:
        db.close()


def test_get_optional_user_resolves_valid_token(client) -> None:
    c, SessionLocal = client
    r = c.post("/auth/register", json={"email": "dave@example.com", "password": "pass1234"})
    token = r.json()["token"]
    db = SessionLocal()
    try:
        u = get_optional_user(authorization=f"Bearer {token}", db=db)
        assert u is not None
        assert u.email == "dave@example.com"
    finally:
        db.close()


def test_plan_mode_override_logic() -> None:
    assert _plan_mode_override(None) is None
    assert _plan_mode_override(User(email="x", password_hash="x", plan="free")) == "free"
    assert _plan_mode_override(User(email="x", password_hash="x", plan="paid")) is None


def test_enforce_quota_anonymous_allowed(monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "free_plan_generation_quota", 1)
    _enforce_quota(None)


def test_enforce_quota_paid_user_unlimited(monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "free_plan_generation_quota", 1)
    u = User(email="x", password_hash="x", plan="paid", generations_used=999)
    _enforce_quota(u)


def test_enforce_quota_free_user_blocked(monkeypatch) -> None:
    from fastapi import HTTPException

    monkeypatch.setattr(config.settings, "free_plan_generation_quota", 5)
    u = User(email="x", password_hash="x", plan="free", generations_used=5)
    with pytest.raises(HTTPException) as excinfo:
        _enforce_quota(u)
    assert excinfo.value.status_code == 402


def test_enforce_quota_zero_means_unlimited(monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "free_plan_generation_quota", 0)
    u = User(email="x", password_hash="x", plan="free", generations_used=99999)
    _enforce_quota(u)


def test_session_expiry_in_future() -> None:
    from datetime import datetime

    exp = session_expiry()
    assert exp > datetime.now(UTC)


def test_expired_session_treated_as_anonymous(client) -> None:
    from datetime import datetime, timedelta

    c, SessionLocal = client
    r = c.post("/auth/register", json={"email": "eve@example.com", "password": "pass1234"})
    token = r.json()["token"]
    db = SessionLocal()
    try:
        sess = db.query(UserSession).filter(UserSession.token == token).first()
        assert sess is not None
        sess.expires_at = datetime.now(UTC) - timedelta(days=1)
        db.commit()
        u = get_optional_user(authorization=f"Bearer {token}", db=db)
        assert u is None
    finally:
        db.close()
