from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PublishLog(Base):
    """Per-publish-attempt audit row — used by the rate limiter to cap daily
    publishes per platform (anti-ban safety net) and to populate analytics.

    A row is written for **every** publish attempt, successful or not
    (errored attempts don't count against the daily cap).
    """

    __tablename__ = "publish_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    # Which platform ran (e.g. "vk", "telegraph", "wordpress", "dry_run").
    platform: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    # Reference to the source entity. subject_type is "article" or "product".
    subject_type: Mapped[str] = mapped_column(String(32), nullable=False)
    subject_id: Mapped[int] = mapped_column(Integer, nullable=False)

    success: Mapped[bool] = mapped_column(default=False, nullable=False)
    error: Mapped[str] = mapped_column(String(512), default="")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False, index=True
    )
