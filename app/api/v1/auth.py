from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from jose import JWTError, jwt
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user, get_db
from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token, get_password_hash, verify_password
from app.db.init_data import seed_rbac
from app.models.entities import Role, User
from app.schemas.user import RefreshTokenRequest, TokenResponse, UserLoginRequest, UserRegisterRequest, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


def _maybe_bootstrap_default_admin(payload: UserLoginRequest, db: Session) -> User | None:
    if not settings.default_admin_enabled:
        return None
    if payload.password != settings.default_admin_password:
        return None
    if payload.username not in {settings.default_admin_username, settings.default_admin_email}:
        return None

    seed_rbac(db)
    admin_role = db.scalar(select(Role).where(Role.code == "admin"))
    bootstrap_user = db.scalar(
        select(User).where(
            or_(User.username == settings.default_admin_username, User.email == settings.default_admin_email)
        )
    )
    if bootstrap_user is None:
        bootstrap_user = User(
            username=settings.default_admin_username,
            email=settings.default_admin_email,
            hashed_password=get_password_hash(settings.default_admin_password),
            is_superuser=True,
        )
        if admin_role is not None:
            bootstrap_user.roles.append(admin_role)
        db.add(bootstrap_user)
        db.flush()
        return bootstrap_user

    bootstrap_user.username = settings.default_admin_username
    bootstrap_user.email = settings.default_admin_email
    bootstrap_user.hashed_password = get_password_hash(settings.default_admin_password)
    bootstrap_user.is_superuser = True
    if admin_role is not None and all(role.code != "admin" for role in bootstrap_user.roles):
        bootstrap_user.roles.append(admin_role)
    db.flush()
    return bootstrap_user


@router.post("/register", response_model=UserResponse, summary="Register a new user")
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)) -> User:
    existing = db.scalar(select(User).where(or_(User.username == payload.username, User.email == payload.email)))
    if existing:
        raise HTTPException(status_code=400, detail="Username or email already exists")
    seed_rbac(db)
    is_first_user = db.scalar(select(func.count(User.id))) == 0
    user = User(username=payload.username, email=payload.email, phone=payload.phone, hashed_password=get_password_hash(payload.password), is_superuser=is_first_user)
    if is_first_user:
        admin_role = db.scalar(select(Role).where(Role.code == "admin"))
        if admin_role is not None:
            user.roles.append(admin_role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse, summary="Login and receive JWT tokens")
def login(payload: UserLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(or_(User.username == payload.username, User.email == payload.username)))
    if user is None or not verify_password(payload.password, user.hashed_password):
        user = _maybe_bootstrap_default_admin(payload, db)
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return TokenResponse(access_token=create_access_token(str(user.id)), refresh_token=create_refresh_token(str(user.id)))


@router.post("/refresh", response_model=TokenResponse, summary="Refresh an access token")
def refresh_token(payload: RefreshTokenRequest) -> TokenResponse:
    try:
        decoded = jwt.decode(payload.refresh_token, settings.jwt_refresh_secret_key, algorithms=[settings.jwt_algorithm])
        subject = str(decoded.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token") from None
    return TokenResponse(access_token=create_access_token(subject), refresh_token=create_refresh_token(subject))


@router.get("/me", response_model=UserResponse, summary="Get current user profile")
def me(current_user: User = Depends(get_current_active_user)) -> User:
    return current_user
