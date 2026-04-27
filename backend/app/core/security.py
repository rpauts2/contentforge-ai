"""Password hashing + opaque session tokens.

Uses bcrypt directly (no passlib) to keep deps minimal. Tokens are opaque
URL-safe strings stored in the user_sessions table — no JWT, no rotating
secret to manage. Sessions expire after 30 days by default.
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta

import bcrypt

SESSION_TTL = timedelta(days=30)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def new_session_token() -> str:
    return secrets.token_urlsafe(48)


def session_expiry(now: datetime | None = None) -> datetime:
    return (now or datetime.now(UTC)) + SESSION_TTL
