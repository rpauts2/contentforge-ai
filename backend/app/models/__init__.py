"""Database models for ContentForge AI."""

from __future__ import annotations


def register_all_models() -> None:
    """Import all model modules so SQLAlchemy registers them on Base.metadata."""
    from app.models import analytics, article, news, niche, product, task, user  # noqa: F401


__all__ = ["register_all_models"]
