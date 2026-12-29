"""Authentication routes: register, login, token, current user."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database.session import get_db
from backend.models.user import User
from backend.schemas.user import Token, UserCreate, UserLogin, UserOut, UserUpdate
from backend.services.activity_service import log_activity
from backend.utils.errors import AuthError, ConflictError
from backend.utils.logging_config import get_logger
from backend.utils.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])


def _create_user(db: Session, payload: UserCreate) -> User:
    email = payload.email.lower().strip()
    username = payload.username.strip()

    if db.query(User).filter(User.email == email).first():
        raise ConflictError("An account with this email already exists.")
    if db.query(User).filter(User.username == username).first():
        raise ConflictError("This username is already taken.")

    user = User(
        email=email,
        username=username,
        full_name=(payload.full_name or "").strip() or None,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    log_activity(db, user.id, "account_created", "Created an account")
    return user


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: Session = Depends(get_db)) -> Token:
    user = _create_user(db, payload)
    return Token(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/login", response_model=Token)
def login(payload: UserLogin, db: Session = Depends(get_db)) -> Token:
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise AuthError("Incorrect email or password.")
    if not user.is_active:
        raise AuthError("This account has been deactivated.")
    log_activity(db, user.id, "login", "Signed in")
    return Token(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/token", response_model=Token)
def login_form(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> Token:
    """OAuth2-compatible token endpoint (used by the Swagger UI)."""
    user = db.query(User).filter(User.email == form.username.lower().strip()).first()
    if user is None or not verify_password(form.password, user.hashed_password):
        raise AuthError("Incorrect email or password.")
    return Token(access_token=create_access_token(user.id), user=UserOut.model_validate(user))



@router.get("/me", response_model=UserOut)
def me(current: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current)


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: UserUpdate,
    current: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    if payload.full_name is not None:
        current.full_name = payload.full_name.strip() or None
    if payload.password:
        current.hashed_password = hash_password(payload.password)
    db.add(current)
    db.commit()
    db.refresh(current)
    return UserOut.model_validate(current)
