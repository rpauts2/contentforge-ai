from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import require_admin
from app.db.session import get_db
from app.models.product import Product
from app.modules.publisher import get_publisher
from app.schemas.product import (
    GenerateProductIn,
    ProductRead,
    PublishProductIn,
    PublishProductResultOut,
)
from app.services.product_service import GenerateProductRequest, generate_product

router = APIRouter()


@router.get("", response_model=list[ProductRead])
def list_products(db: Session = Depends(get_db), limit: int = 50) -> list[Product]:
    return db.query(Product).order_by(Product.id.desc()).limit(limit).all()


@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: int, db: Session = Depends(get_db)) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="product not found")
    return product


@router.post(
    "/generate",
    response_model=ProductRead,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
def generate(payload: GenerateProductIn, db: Session = Depends(get_db)) -> Product:
    try:
        return generate_product(
            db,
            GenerateProductRequest(
                niche_id=payload.niche_id,
                type=payload.type,
                title=payload.title,
                target_audience=payload.target_audience,
                extra_instructions=payload.extra_instructions,
            ),
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@router.post(
    "/{product_id}/publish",
    response_model=PublishProductResultOut,
    dependencies=[Depends(require_admin)],
)
def publish(
    product_id: int, payload: PublishProductIn, db: Session = Depends(get_db)
) -> PublishProductResultOut:
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="product not found")
    publisher = get_publisher(payload.platform)
    result = publisher.publish_product(
        title=product.title,
        description=product.description,
        files=list(product.files or []),
        meta={
            "price_usd": payload.price_usd,
            "tags": payload.tags or list(product.tags or []),
        },
    )
    product.platform = publisher.platform
    if result.success:
        if publisher.platform == "etsy":
            product.etsy_listing_id = result.external_id
        product.external_url = result.url
        product.status = "published_draft" if result.needs_manual_review else "published"
    else:
        product.status = "publish_failed"
    db.commit()
    return PublishProductResultOut(**result.__dict__)
