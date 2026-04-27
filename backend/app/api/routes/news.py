from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import require_admin
from app.db.session import get_db
from app.models.news import News
from app.models.niche import Niche
from app.modules.news_scraper import scrape_for_niche
from app.schemas.news import NewsRead, NewsScrapeRequest

router = APIRouter()


@router.get("", response_model=list[NewsRead])
def list_news(
    niche_id: int | None = None, limit: int = 50, db: Session = Depends(get_db)
) -> list[News]:
    q = db.query(News)
    if niche_id is not None:
        q = q.filter_by(niche_id=niche_id)
    return q.order_by(News.id.desc()).limit(limit).all()


@router.post("/scrape", response_model=dict, dependencies=[Depends(require_admin)])
def trigger_scrape(payload: NewsScrapeRequest, db: Session = Depends(get_db)) -> dict:
    if payload.niche_id is not None:
        niche = db.get(Niche, payload.niche_id)
        if not niche:
            raise HTTPException(status_code=404, detail="niche not found")
        niches = [niche]
    else:
        niches = db.query(Niche).filter_by(enabled=True).all()
    total = 0
    for niche in niches:
        for item in scrape_for_niche(niche.slug, payload.keywords):
            db.add(
                News(
                    niche_id=niche.id,
                    title=item.title,
                    url=item.url,
                    source=item.source,
                    summary=item.summary,
                    published_at=item.published_at,
                    relevance_score=item.relevance_score,
                    facts=item.facts or [],
                )
            )
            total += 1
        db.commit()
    return {"stored": total, "niches": len(niches)}
