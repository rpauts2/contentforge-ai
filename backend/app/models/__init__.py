"""Database models for ContentForge AI."""

from __future__ import annotations


def register_all_models() -> None:
    """Import all model modules so SQLAlchemy registers them on Base.metadata."""
    from app.models import (  # noqa: F401
        analytics,
        article,
        news,
        niche,
        product,
        publish_log,
        task,
        user,
    )


__all__ = ["register_all_models"]
