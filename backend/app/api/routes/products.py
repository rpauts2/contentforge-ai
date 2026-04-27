from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import require_admin
from app.db.session import get_db
from app.models.product import Product
from app.schemas.product import GenerateProductIn, ProductRead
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
