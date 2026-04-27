from __future__ import annotations

from sqlalchemy import JSON, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.niche import Niche


class Product(Base, TimestampMixin):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    niche_id: Mapped[int] = mapped_column(ForeignKey("niches.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(32), nullable=False)  # canva | pdf | checklist | planner | infographic
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    files: Mapped[list] = mapped_column(JSON, default=list)
    cover_url: Mapped[str] = mapped_column(String(1024), default="")
    tags: Mapped[list] = mapped_column(JSON, default=list)
    price_cents: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    platform: Mapped[str] = mapped_column(String(64), default="")
    etsy_listing_id: Mapped[str] = mapped_column(String(128), default="")
    external_url: Mapped[str] = mapped_column(String(1024), default="")
    sales_count: Mapped[int] = mapped_column(Integer, default=0)
    views_count: Mapped[int] = mapped_column(Integer, default=0)
    favorites_count: Mapped[int] = mapped_column(Integer, default=0)

    niche = relationship(Niche)
