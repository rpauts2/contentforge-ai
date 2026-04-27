"""Admin token guard for write endpoints.

Behaviour:
- If ``ADMIN_API_TOKEN`` is empty (default), the dependency is a no-op so
  development setups stay frictionless.
- If set, write endpoints require ``Authorization: Bearer <token>`` and reject
  with 401 otherwise.
"""

from __future__ import annotations

from fastapi import Header, HTTPException, status

from app.core.config import settings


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
