"""Tests for /billing endpoints — checkout creation, webhook signature handling."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes.billing import router as billing_router
from app.core import config
from app.core.security import new_session_token, session_expiry
from app.db.base import Base
from app.db.session import get_db
from app.models import register_all_models
from app.models.user import User, UserSession


@pytest.fixture()
def app_and_session():
    register_all_models()
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    db_seed = SessionLocal()
    user = User(email="alice@example.com", password_hash="x", plan="free")
    db_seed.add(user)
    db_seed.commit()
    db_seed.refresh(user)
    user_id = user.id
    token = new_session_token()
    db_seed.add(UserSession(token=token, user_id=user.id, expires_at=session_expiry()))
    db_seed.commit()
    db_seed.close()

    app = FastAPI()
    app.include_router(billing_router, prefix="/billing")

    def override_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client, SessionLocal, user_id


def test_checkout_503_when_stripe_unconfigured(app_and_session, monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "stripe_secret_key", "")
    monkeypatch.setattr(config.settings, "stripe_price_id", "")
    client, _, _ = app_and_session
    res = client.post("/billing/checkout")
    assert res.status_code == 503
    assert "stripe" in res.json()["detail"].lower()


def test_checkout_creates_session_url(app_and_session, monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "stripe_secret_key", "sk_test_xxx")
    monkeypatch.setattr(config.settings, "stripe_price_id", "price_xxx")
    monkeypatch.setattr(config.settings, "frontend_url", "http://localhost:3000")
    client, SessionLocal, user_id = app_and_session

    fake_customer = MagicMock(id="cus_test_123")
    fake_session = MagicMock(url="https://checkout.stripe.com/c/pay/test")

    with patch("stripe.Customer.create", return_value=fake_customer) as cust_create, patch(
        "stripe.checkout.Session.create", return_value=fake_session
    ) as sess_create:
        res = client.post("/billing/checkout")
        assert res.status_code == 200, res.text
        assert res.json()["checkout_url"] == "https://checkout.stripe.com/c/pay/test"
        cust_create.assert_called_once()
        sess_create.assert_called_once()

    db = SessionLocal()
    try:
        u = db.get(User, user_id)
        assert u.stripe_customer_id == "cus_test_123"
    finally:
        db.close()


def test_checkout_reuses_existing_customer(app_and_session, monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "stripe_secret_key", "sk_test_xxx")
    monkeypatch.setattr(config.settings, "stripe_price_id", "price_xxx")
    client, SessionLocal, user_id = app_and_session

    db = SessionLocal()
    try:
        u = db.get(User, user_id)
        u.stripe_customer_id = "cus_existing"
        db.commit()
    finally:
        db.close()

    fake_session = MagicMock(url="https://checkout.stripe.com/c/pay/test")
    with patch("stripe.Customer.create") as cust_create, patch(
        "stripe.checkout.Session.create", return_value=fake_session
    ):
        res = client.post("/billing/checkout")
        assert res.status_code == 200
        cust_create.assert_not_called()


def test_webhook_503_when_secret_unconfigured(app_and_session, monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "stripe_webhook_secret", "")
    client, _, _ = app_and_session
    res = client.post("/billing/webhook", content=b"{}")
    assert res.status_code == 503


def test_webhook_invalid_signature_400(app_and_session, monkeypatch) -> None:
    import stripe

    monkeypatch.setattr(config.settings, "stripe_webhook_secret", "whsec_test")
    client, _, _ = app_and_session
    with patch(
        "stripe.Webhook.construct_event",
        side_effect=stripe.error.SignatureVerificationError("bad sig", ""),
    ):
        res = client.post("/billing/webhook", content=b"{}", headers={"stripe-signature": "x"})
    assert res.status_code == 400


def test_webhook_checkout_completed_upgrades_user(app_and_session, monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "stripe_webhook_secret", "whsec_test")
    client, SessionLocal, user_id = app_and_session

    event = {
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "metadata": {"user_id": str(user_id)},
                "subscription": "sub_test_123",
                "customer": "cus_test",
            }
        },
    }
    with patch("stripe.Webhook.construct_event", return_value=event):
        res = client.post(
            "/billing/webhook", content=b"{}", headers={"stripe-signature": "x"}
        )
    assert res.status_code == 200

    db = SessionLocal()
    try:
        u = db.get(User, user_id)
        assert u.plan == "paid"
        assert u.stripe_subscription_id == "sub_test_123"
    finally:
        db.close()


def test_webhook_subscription_deleted_downgrades(app_and_session, monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "stripe_webhook_secret", "whsec_test")
    client, SessionLocal, user_id = app_and_session

    db = SessionLocal()
    try:
        u = db.get(User, user_id)
        u.plan = "paid"
        u.stripe_customer_id = "cus_alice"
        db.commit()
    finally:
        db.close()

    event = {
        "type": "customer.subscription.deleted",
        "data": {"object": {"customer": "cus_alice", "status": "canceled"}},
    }
    with patch("stripe.Webhook.construct_event", return_value=event):
        res = client.post(
            "/billing/webhook", content=b"{}", headers={"stripe-signature": "x"}
        )
    assert res.status_code == 200

    db = SessionLocal()
    try:
        u = db.get(User, user_id)
        assert u.plan == "free"
    finally:
        db.close()


def test_webhook_unknown_event_no_op(app_and_session, monkeypatch) -> None:
    monkeypatch.setattr(config.settings, "stripe_webhook_secret", "whsec_test")
    client, SessionLocal, user_id = app_and_session

    event = {"type": "invoice.paid", "data": {"object": {}}}
    with patch("stripe.Webhook.construct_event", return_value=event):
        res = client.post(
            "/billing/webhook", content=b"{}", headers={"stripe-signature": "x"}
        )
    assert res.status_code == 200
    db = SessionLocal()
    try:
        u = db.get(User, user_id)
        assert u.plan == "free"
    finally:
        db.close()
