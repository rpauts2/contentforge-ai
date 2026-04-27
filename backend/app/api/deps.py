"""Per-user authentication dependencies.

Bearer-token sessions stored in the ``user_sessions`` table. ``get_current_user``
raises 401 if no/invalid/expired token; ``get_optional_user`` returns ``None``
in the same situations so anonymous access keeps working in dev mode (when
``ADMIN_API_TOKEN`` is also empty).
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import User, UserSession


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    if not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    return token or None


def _resolve_user(token: str | None, db: Session) -> User | None:
    if not token:
        return None
    sess = db.query(UserSession).filter(UserSession.token == token).first()
    if not sess:
        return None
    expires = sess.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if expires < datetime.now(UTC):
        return None
    return db.get(User, sess.user_id)


def get_optional_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    return _resolve_user(_extract_bearer(authorization), db)


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    user = _resolve_user(_extract_bearer(authorization), db)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="authentication required"
        )
    return user


def require_paid(user: User = Depends(get_current_user)) -> User:
    if user.plan != "paid":
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail="paid plan required")
    return user
