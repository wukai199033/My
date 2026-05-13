from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.orm import Session, load_only, selectinload

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.entities import Role, User
from app.services.access_control import collect_permission_codes

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        token_type = payload.get("type")
        if token_type != "access":
            raise credentials_exception
        user_id = int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        raise credentials_exception from None

    user = db.scalar(
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.roles).selectinload(Role.permissions), selectinload(User.security_policy))
    )
    if user is None:
        raise credentials_exception
    return user


def get_current_basic_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        token_type = payload.get("type")
        if token_type != "access":
            raise credentials_exception
        user_id = int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        raise credentials_exception from None

    user = db.scalar(
        select(User)
        .where(User.id == user_id)
        .options(load_only(User.id, User.username, User.email, User.phone, User.status, User.is_superuser))
    )
    if user is None:
        raise credentials_exception
    return user


def get_optional_current_user(token: str | None = Depends(oauth2_scheme_optional), db: Session = Depends(get_db)) -> User | None:
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        token_type = payload.get("type")
        if token_type != "access":
            return None
        user_id = int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        return None
    return db.scalar(
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.roles).selectinload(Role.permissions), selectinload(User.security_policy))
    )


def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    if current_user.status != "active":
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


def get_current_active_basic_user(current_user: User = Depends(get_current_basic_user)) -> User:
    if current_user.status != "active":
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


def get_optional_current_active_user(current_user: User | None = Depends(get_optional_current_user)) -> User | None:
    if current_user is None:
        return None
    if current_user.status != "active":
        return None
    return current_user


def require_admin_user(current_user: User = Depends(get_current_active_user)) -> User:
    if current_user.is_superuser or any(role.code == "admin" for role in current_user.roles):
        return current_user
    raise HTTPException(status_code=403, detail="Admin role required")


def require_superuser(current_user: User = Depends(get_current_active_user)) -> User:
    if current_user.is_superuser:
        return current_user
    raise HTTPException(status_code=403, detail="Superuser required")


def require_permission(permission_code: str):
    def dependency(current_user: User = Depends(get_current_active_user)) -> User:
        if current_user.is_superuser:
            return current_user
        permissions = collect_permission_codes(current_user)
        if permission_code not in permissions:
            raise HTTPException(status_code=403, detail=f"Missing permission: {permission_code}")
        return current_user

    return dependency
