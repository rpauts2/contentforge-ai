"""Admin token guard for write endpoints.

Behaviour:
- If ``ADMIN_API_TOKEN`` is empty (default), the dependency is a no-op so
  development setups stay frictionless.
- If set, write endpoints require ``Authorization: Bearer <token>`` and reject
  with 401 otherwise.
- ``require_admin_or_user`` additionally accepts a valid per-user session token
  (see ``app.api.deps.get_optional_user``) so logged-in users can hit endpoints
  that are guarded for "anyone authenticated", e.g. /articles/generate.
"""

from __future__ import annotations

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db


def require_admin(authorization: str | None = Header(default=None)) -> None:
    if not settings.admin_api_token:
        return
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="missing bearer token"
        )
    token = authorization.split(" ", 1)[1].strip()
    if token != settings.admin_api_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token")


def require_admin_or_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> None:
    """Permissive variant: passes if (a) admin_api_token is unset, or
    (b) the bearer matches admin_api_token, or (c) the bearer matches a
    user_session row.
    """
    if not settings.admin_api_token:
        return
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="missing bearer token"
        )
    token = authorization.split(" ", 1)[1].strip()
    if token == settings.admin_api_token:
        return
    # Lazy import to avoid circular dependency with app.api.deps.
    from app.models.user import UserSession  # noqa: PLC0415

    sess = db.query(UserSession).filter(UserSession.token == token).first()
    if sess is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid token")
