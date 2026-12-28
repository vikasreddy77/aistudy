"""Password hashing, JWT handling and the current-user dependency."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database.session import get_db
from backend.models.user import User
from backend.utils.errors import AuthError
from backend.utils.logging_config import get_logger

logger = get_logger(__name__)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt."""
    if not password:
        raise AuthError("Password must not be empty")
    pwd = password.encode("utf-8")[:72]  # bcrypt hard limit
    return bcrypt.hashpw(pwd, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    if not password or not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8")[:72], hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: int, expires_minutes: int | None = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.access_token_expire_minutes
    )
    payload = {"sub": str(user_id), "exp": expire, "iat": datetime.now(timezone.utc)}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_token(token: str) -> int:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except JWTError as exc:  # expired / tampered / malformed
        raise AuthError("Invalid or expired authentication token") from exc
    subject = payload.get("sub")
    if subject is None:
        raise AuthError("Invalid authentication token")
    try:
        return int(subject)
    except (TypeError, ValueError) as exc:
        raise AuthError("Invalid authentication token") from exc


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency resolving the authenticated user from a bearer token."""
    if not token:
        raise AuthError("Authentication required. Please sign in.")
    user_id = decode_token(token)
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthError("Account not found or inactive")
    return user
