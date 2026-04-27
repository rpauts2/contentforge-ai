from fastapi import APIRouter

from app.core.config import settings
from app.services.ai_engine import get_ai_engine

router = APIRouter()


@router.get("/info")
def info() -> dict:
    engine = get_ai_engine()
    return {
        "ai_mode": settings.ai_mode,
        "providers_configured": [
            {"name": p.name, "tier": p.tier, "default_model": p.default_model}
            for p in engine.configured_providers()
        ],
    }
