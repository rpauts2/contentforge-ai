from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import require_admin, require_admin_or_user
from app.api.deps import get_optional_user
from app.core.config import settings
from app.db.session import get_db
from app.models.article import Article
from app.models.user import User
from app.modules import ai_detection, publish_limits
from app.modules.content_quality import score_article
from app.modules.publisher import get_publisher
from app.schemas.article import (
    ArticleAuditOut,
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
    dependencies=[Depends(require_admin_or_user)],
)
def generate(
    payload: GenerateArticleIn,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
) -> Article:
    mode_override = _plan_mode_override(user)
    _enforce_quota(user)
    try:
        article = generate_article(
            db,
            GenerateArticleRequest(
                niche_id=payload.niche_id,
                topic=payload.topic,
                keyword=payload.keyword,
                target_word_count=payload.target_word_count,
                extra_instructions=payload.extra_instructions,
                mode_override=mode_override,
                generate_cover=payload.generate_cover,
            ),
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    if user is not None:
        user.generations_used += 1
        db.commit()
    return article


def _plan_mode_override(user: User | None) -> str | None:
    """Free users hit free providers only; paid users use 'auto' fallback chain."""
    if user is None:
        return None
    return "free" if user.plan == "free" else None


def _enforce_quota(user: User | None) -> None:
    if user is None or user.plan == "paid":
        return
    quota = settings.free_plan_generation_quota
    if quota and user.generations_used >= quota:
        raise HTTPException(
            status_code=402,
            detail=(
                f"Free plan quota exhausted ({quota} generations). "
                "Upgrade to paid plan via /billing/checkout."
            ),
        )


@router.get("/{article_id}/audit", response_model=ArticleAuditOut)
def audit_article(article_id: int, db: Session = Depends(get_db)) -> ArticleAuditOut:
    article = db.get(Article, article_id)
    if not article:
        raise HTTPException(status_code=404, detail="article not found")
    target = max(article.word_count or 1500, 100)
    keyword = article.keywords[0] if article.keywords else ""
    report = score_article(article.content, target_word_count=target, keyword=keyword)
    return ArticleAuditOut(
        article_id=article.id,
        score=report.score,
        word_count=report.word_count,
        keyword_density=report.keyword_density,
        has_meta_block=report.has_meta_block,
        h2_count=report.h2_count,
        h3_count=report.h3_count,
        forbidden_hits=report.forbidden_hits,
        issues=report.issues,
        meta_title=report.meta.title,
        meta_description=report.meta.description,
        meta_slug=report.meta.slug,
        meta_keywords=report.meta.keywords,
    )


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

    if ai_detection.needs_check(publisher.platform):
        detection = ai_detection.check_text(article.content)
        if not detection.human_enough:
            msg = (
                f"ai_detection_blocked: {detection.provider} scored "
                f"{detection.ai_score:.2f} (max allowed "
                f"{settings.ai_detection_max_score:.2f}). Regenerate with a "
                f"different seed or lower the quality bar."
            )
            publish_limits.record(
                db,
                platform=publisher.platform,
                subject_type="article",
                subject_id=article.id,
                success=False,
                error=msg,
            )
            db.commit()
            return PublishResultOut(
                success=False,
                platform=publisher.platform,
                external_id="",
                url="",
                error=msg,
                needs_manual_review=False,
            )

    decision = publish_limits.check(db, publisher.platform)
    if not decision.allowed:
        result = publish_limits.blocked_result(publisher.platform, decision.reason)
        publish_limits.record(
            db,
            platform=publisher.platform,
            subject_type="article",
            subject_id=article.id,
            success=False,
            error=decision.reason,
        )
        db.commit()
        return PublishResultOut(**result.__dict__)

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
    publish_limits.record(
        db,
        platform=publisher.platform,
        subject_type="article",
        subject_id=article.id,
        success=result.success,
        error=result.error or "",
    )
    db.commit()
    return PublishResultOut(**result.__dict__)
