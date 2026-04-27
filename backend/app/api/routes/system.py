from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.auth import require_admin
from app.core.config import settings
from app.modules.publisher import available_publishers
from app.services.ai_engine import get_ai_engine

router = APIRouter()


@router.get("/info")
def info() -> dict:
    engine = get_ai_engine()
    return {
        "ai_mode": settings.ai_mode,
        "auth_required": bool(settings.admin_api_token),
        "providers_configured": [
            {"name": p.name, "tier": p.tier, "default_model": p.default_model}
            for p in engine.configured_providers()
        ],
        "providers_free": [
            {"name": p.name, "default_model": p.default_model}
            for p in engine.configured_providers("free")
        ],
        "providers_paid": [
            {"name": p.name, "default_model": p.default_model}
            for p in engine.configured_providers("paid")
        ],
        "publishers": available_publishers(),
        "billing": {
            "stripe_enabled": bool(settings.stripe_secret_key and settings.stripe_price_id),
            "free_plan_quota": settings.free_plan_generation_quota,
        },
    }


class ModeUpdateIn(BaseModel):
    mode: Literal["free", "paid", "auto"]


@router.post("/mode", dependencies=[Depends(require_admin)])
def set_mode(payload: ModeUpdateIn) -> dict:
    """Hot-switch AI mode in-process. Doesn't persist across restarts —
    set ``AI_MODE`` in .env for that. Useful for the dashboard toggle."""
    if payload.mode not in ("free", "paid", "auto"):
        raise HTTPException(status_code=400, detail="invalid mode")
    settings.ai_mode = payload.mode
    return {"ai_mode": settings.ai_mode}
