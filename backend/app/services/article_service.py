from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models.article import Article
from app.models.niche import Niche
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


def generate_article(db: Session, req: GenerateArticleRequest) -> Article:
    niche = db.get(Niche, req.niche_id)
    if niche is None:
        raise ValueError(f"Niche {req.niche_id} not found")

    news = scrape_for_niche(niche.slug, [req.keyword] if req.keyword else [])
    news_snippets = [f"{n.title} — {n.source}" for n in news[:3]]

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

    article = Article(
        niche_id=niche.id,
        title=req.topic,
        content=result.text,
        keywords=[req.keyword] if req.keyword else [],
        status="draft",
        provider=result.provider,
        model=result.model,
        word_count=len(result.text.split()),
    )
    db.add(article)
    db.commit()
    db.refresh(article)
    return article
