from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import require_admin
from app.db.session import get_db
from app.models.article import Article
from app.modules.publisher import get_publisher
from app.schemas.article import (
    ArticleRead,
    GenerateArticleIn,
    PublishIn,
    PublishResultOut,
)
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


@router.post(
    "/{article_id}/publish",
    response_model=PublishResultOut,
    dependencies=[Depends(require_admin)],
)
def publish(
    article_id: int, payload: PublishIn, db: Session = Depends(get_db)
) -> PublishResultOut:
    article = db.get(Article, article_id)
    if not article:
        raise HTTPException(status_code=404, detail="article not found")
    publisher = get_publisher(payload.platform)
    result = publisher.publish_article(
        title=article.title,
        content=article.content,
        meta={"meta_description": article.meta_description},
    )
    article.platform = publisher.platform
    if result.success:
        article.platform_post_id = result.external_id
        article.external_url = result.url
        article.status = "published_draft" if result.needs_manual_review else "published"
    else:
        article.status = "publish_failed"
    db.commit()
    return PublishResultOut(**result.__dict__)
