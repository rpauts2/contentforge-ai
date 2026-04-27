from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import require_admin
from app.db.session import get_db
from app.models.article import Article
from app.schemas.article import ArticleRead, GenerateArticleIn
from app.services.article_service import GenerateArticleRequest, generate_article

router = APIRouter()


@router.get("", response_model=list[ArticleRead])
def list_articles(db: Session = Depends(get_db), limit: int = 50) -> list[Article]:
    return db.query(Article).order_by(Article.id.desc()).limit(limit).all()


@router.get("/{article_id}", response_model=ArticleRead)
def get_article(article_id: int, db: Session = Depends(get_db)) -> Article:
    article = db.get(Article, article_id)
    if not article:
        raise HTTPException(status_code=404, detail="article not found")
    return article


@router.post(
    "/generate",
    response_model=ArticleRead,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
def generate(payload: GenerateArticleIn, db: Session = Depends(get_db)) -> Article:
    try:
        return generate_article(
            db,
            GenerateArticleRequest(
                niche_id=payload.niche_id,
                topic=payload.topic,
                keyword=payload.keyword,
                target_word_count=payload.target_word_count,
                extra_instructions=payload.extra_instructions,
            ),
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
