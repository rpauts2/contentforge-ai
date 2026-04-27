from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.niche import Niche
from app.schemas.niche import NicheCreate, NicheRead

router = APIRouter()


@router.get("", response_model=list[NicheRead])
def list_niches(db: Session = Depends(get_db)) -> list[Niche]:
    return db.query(Niche).order_by(Niche.id).all()


@router.post("", response_model=NicheRead, status_code=201)
def create_niche(payload: NicheCreate, db: Session = Depends(get_db)) -> Niche:
    if db.query(Niche).filter_by(slug=payload.slug).first():
        raise HTTPException(status_code=409, detail="niche with this slug already exists")
    niche = Niche(**payload.model_dump())
    db.add(niche)
    db.commit()
    db.refresh(niche)
    return niche
