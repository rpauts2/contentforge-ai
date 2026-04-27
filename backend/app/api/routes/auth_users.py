"""User registration / login / logout / current user.

Routes are mounted under ``/auth`` in ``api/router.py``. Note the existing
``app/api/auth.py`` module hosts the admin-token guard (different concept,
process-wide single token); this file is the per-user session layer.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import (
    hash_password,
    new_session_token,
    session_expiry,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User, UserSession
from app.schemas.user import AuthResponse, LoginIn, RegisterIn, UserOut

router = APIRouter()


def _create_session(db: Session, user: User) -> str:
    token = new_session_token()
    sess = UserSession(token=token, user_id=user.id, expires_at=session_expiry())
    db.add(sess)
    db.commit()
    return token


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)) -> AuthResponse:
    email = payload.email.lower().strip()
    user = User(email=email, password_hash=hash_password(payload.password), plan="free")
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="email already registered")
    db.refresh(user)
    token = _create_session(db, user)
    return AuthResponse(token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginIn, db: Session = Depends(get_db)) -> AuthResponse:
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid email or password"
        )
    token = _create_session(db, user)
    return AuthResponse(token=token, user=UserOut.model_validate(user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    db.query(UserSession).filter(UserSession.user_id == user.id).delete()
    db.commit()


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)
