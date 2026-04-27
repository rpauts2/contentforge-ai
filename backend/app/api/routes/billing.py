"""Stripe Checkout + webhook for the paid plan upgrade.

Falls back to a clear 503 if Stripe isn't configured, so the dashboard can
display a helpful message rather than crashing.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from loguru import logger
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import CheckoutOut

router = APIRouter()


def _stripe_or_503():
    if not settings.stripe_secret_key or not settings.stripe_price_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stripe is not configured (set STRIPE_SECRET_KEY + STRIPE_PRICE_ID)",
        )
    import stripe  # noqa: PLC0415  — lazy import keeps tests dep-free

    stripe.api_key = settings.stripe_secret_key
    return stripe


@router.post("/checkout", response_model=CheckoutOut)
def create_checkout(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CheckoutOut:
    stripe = _stripe_or_503()
    if not user.stripe_customer_id:
        customer = stripe.Customer.create(email=user.email, metadata={"user_id": str(user.id)})
        user.stripe_customer_id = customer.id
        db.commit()
    session = stripe.checkout.Session.create(
        customer=user.stripe_customer_id,
        mode="subscription",
        line_items=[{"price": settings.stripe_price_id, "quantity": 1}],
        success_url=f"{settings.frontend_url}/billing/success?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{settings.frontend_url}/pricing?canceled=1",
        metadata={"user_id": str(user.id)},
        allow_promotion_codes=True,
    )
    return CheckoutOut(checkout_url=session.url or "")


@router.post("/webhook", status_code=status.HTTP_200_OK)
async def stripe_webhook(request: Request, db: Session = Depends(get_db)) -> dict:
    """Stripe sends us subscription lifecycle events.

    We only care about: checkout.session.completed (mark paid),
    customer.subscription.deleted/updated (downgrade on cancel).
    """
    if not settings.stripe_webhook_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Webhook secret not configured",
        )
    import stripe  # noqa: PLC0415

    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.stripe_webhook_secret
        )
    except (ValueError, stripe.error.SignatureVerificationError) as exc:
        raise HTTPException(status_code=400, detail=f"invalid webhook: {exc}")

    event_type = event.get("type", "")
    obj = event.get("data", {}).get("object", {})
    user_id_meta = obj.get("metadata", {}).get("user_id") if isinstance(obj, dict) else None

    if event_type == "checkout.session.completed":
        user = _find_user(db, user_id_meta, obj.get("customer"))
        if user is not None:
            user.plan = "paid"
            user.stripe_subscription_id = obj.get("subscription", "") or ""
            db.commit()
            logger.info("user {} upgraded to paid", user.id)
    elif event_type in {"customer.subscription.deleted", "customer.subscription.updated"}:
        sub_status = obj.get("status", "")
        customer_id = obj.get("customer", "")
        user = (
            db.query(User).filter(User.stripe_customer_id == customer_id).first()
            if customer_id
            else None
        )
        if user and sub_status in {"canceled", "unpaid", "incomplete_expired"}:
            user.plan = "free"
            db.commit()
            logger.info("user {} downgraded to free (sub {})", user.id, sub_status)

    return {"received": True}


def _find_user(db: Session, user_id_meta: str | None, customer_id: str | None) -> User | None:
    if user_id_meta and user_id_meta.isdigit():
        return db.get(User, int(user_id_meta))
    if customer_id:
        return db.query(User).filter(User.stripe_customer_id == customer_id).first()
    return None
