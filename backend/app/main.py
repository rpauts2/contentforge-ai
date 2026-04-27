from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from loguru import logger
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError

from app.api.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import register_all_models
from app.models.niche import Niche
from app.prompts.niches import DEFAULT_NICHES
from app.scheduler import start_scheduler, stop_scheduler


def _ensure_publisher_columns() -> None:
    """Idempotent schema patch: add columns introduced after initial create_all().

    Alembic проект пока пустой (рефакторим постепенно), а create_all() не
    делает ALTER TABLE. Здесь лёгкая миграция на Postgres через
    ADD COLUMN IF NOT EXISTS — чтобы локальные dev-БД и тестовые runtime DB
    не требовали ручного пересоздания при добавлении publish-полей.
    """
    if engine.dialect.name != "postgresql":
        return
    patches = [
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS external_url VARCHAR(1024) DEFAULT ''",
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS cover_url VARCHAR(1024) DEFAULT ''",
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS quality_score INTEGER DEFAULT 0",
        "ALTER TABLE articles ADD COLUMN IF NOT EXISTS quality_report JSON DEFAULT '{}'::json",
        "ALTER TABLE products ADD COLUMN IF NOT EXISTS external_url VARCHAR(1024) DEFAULT ''",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS stripe_subscription_id VARCHAR(64) DEFAULT ''",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS generations_used INTEGER DEFAULT 0",
    ]
    with engine.begin() as conn:
        for sql in patches:
            try:
                conn.execute(text(sql))
            except Exception as exc:  # noqa: BLE001 — best-effort patch
                logger.warning("schema patch failed ({}): {}", sql, exc)


def _seed_default_niches() -> None:
    with SessionLocal() as db:
        existing = {row[0] for row in db.execute(select(Niche.slug)).all()}
        added = 0
        for spec in DEFAULT_NICHES:
            if spec.slug in existing:
                continue
            db.add(
                Niche(
                    slug=spec.slug,
                    name=spec.name,
                    voice=spec.voice,
                    references=spec.references,
                    style_config=spec.style_config,
                    enabled=True,
                )
            )
            added += 1
        if added:
            db.commit()
            logger.info("seeded {} default niches", added)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    register_all_models()
    try:
        Base.metadata.create_all(bind=engine)
        _ensure_publisher_columns()
        _seed_default_niches()
    except OperationalError as exc:
        logger.warning("DB not reachable on startup, skipping seed: {}", exc)
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


app = FastAPI(title="ContentForge AI", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_storage_dir = Path(settings.storage_local_dir)
_storage_dir.mkdir(parents=True, exist_ok=True)
_static_mount = settings.storage_public_base_url
if _static_mount.startswith("/"):
    app.mount(_static_mount, StaticFiles(directory=str(_storage_dir)), name="storage")

app.include_router(api_router)


@app.get("/")
def root() -> dict:
    return {
        "name": "ContentForge AI",
        "version": "0.1.0",
        "docs": "/docs",
    }
