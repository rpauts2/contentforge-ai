from __future__ import annotations

from dataclasses import asdict, dataclass

from loguru import logger
from sqlalchemy.orm import Session

from app.models.article import Article
from app.models.niche import Niche
from app.modules.content_quality import score_article
from app.modules.cover_generator import CoverRequest, generate_and_upload_cover
from app.modules.news_scraper import scrape_for_niche
from app.prompts.builder import (
    ArticleBrief,
    build_article_system_prompt,
    build_article_user_prompt,
)
from app.services.ai_engine import get_ai_engine


@dataclass
class GenerateArticleRequest:
    niche_id: int
    topic: str
    keyword: str = ""
    target_word_count: int = 1500
    extra_instructions: str = ""
    mode_override: str | None = None
    generate_cover: bool = True


def generate_article(db: Session, req: GenerateArticleRequest) -> Article:
    niche = db.get(Niche, req.niche_id)
    if niche is None:
        raise ValueError(f"Niche {req.niche_id} not found")

    news = scrape_for_niche(niche.slug, [req.keyword] if req.keyword else [])
    news_snippets = [f"{n.title} — {n.source}" for n in news[:5]]

    system = build_article_system_prompt(
        niche_name=niche.name,
        voice=niche.voice or "",
        references=niche.references or "",
        keyword=req.keyword,
        news_snippets=news_snippets,
    )
    user = build_article_user_prompt(
        ArticleBrief(
            topic=req.topic,
            keyword=req.keyword,
            target_word_count=req.target_word_count,
            extra_instructions=req.extra_instructions,
        )
    )

    engine = get_ai_engine()
    result = engine.complete(
        system=system,
        user=user,
        max_tokens=8000,
        temperature=0.75,
        mode_override=req.mode_override,
    )

    report = score_article(
        result.text, target_word_count=req.target_word_count, keyword=req.keyword
    )

    title = report.meta.title or req.topic
    slug = report.meta.slug
    meta_description = report.meta.description[:320]
    keywords = report.meta.keywords or ([req.keyword] if req.keyword else [])

    cover_url = ""
    if req.generate_cover:
        try:
            cover_url = generate_and_upload_cover(
                CoverRequest(
                    title=title,
                    niche_slug=niche.slug,
                    style_config=niche.style_config or {},
                    product_type="article",
                )
            )
        except Exception as exc:  # noqa: BLE001 — degrade gracefully
            logger.warning("article cover generation failed: {}", exc)

    article = Article(
        niche_id=niche.id,
        title=title,
        slug=slug,
        content=result.text,
        meta_description=meta_description,
        keywords=keywords,
        status="draft",
        provider=result.provider,
        model=result.model,
        word_count=report.word_count,
        cover_url=cover_url,
        quality_score=report.score,
        quality_report=_report_to_dict(report),
    )
    db.add(article)
    db.commit()
    db.refresh(article)
    return article


def _report_to_dict(report) -> dict:  # noqa: ANN001 — local helper
    data = asdict(report)
    # `meta` nested dataclass is already plain via asdict; cast keywords to list.
    return data
