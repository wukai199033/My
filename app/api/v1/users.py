from __future__ import annotations
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_active_user, get_db, require_superuser
from app.core.config import settings
from app.core.security import get_password_hash, verify_password
from app.models.entities import Role, User, UserSecurityPolicy, UserStatus
from app.schemas.access_control import (
    BatchUserRolesRequest,
    BatchUserRolesResponse,
    ChangePasswordRequest,
    ForcePasswordExpireRequest,
    PaginatedUsersResponse,
    UpdateUsernameRequest,
    UsernameAvailabilityResponse,
)
from app.schemas.user import AssignRolesRequest, UserResponse
from app.services.access_control import validate_password_strength, validate_username
from app.services.audit_logs import write_audit_log

router = APIRouter(prefix="/users", tags=["users"])


def _user_options():
    return (
        selectinload(User.roles).selectinload(Role.permissions),
        selectinload(User.security_policy),
    )


def _security_expire_at() -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=max(settings.security_password_expire_days, 1))


def _get_or_create_security_policy(db: Session, user: User) -> UserSecurityPolicy:
    if user.security_policy is None:
        user.security_policy = UserSecurityPolicy(user=user)
        db.add(user.security_policy)
        db.flush()
    return user.security_policy


def _load_user_for_update(db: Session, user_id: int) -> User:
    statement = (
        select(User)
        .where(User.id == user_id)
        .options(*_user_options())
        .with_for_update()
    )
    user = db.scalars(statement).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.get("", response_model=PaginatedUsersResponse, summary="List users")
def list_users(
    keyword: str | None = Query(default=None),
    status: UserStatus | None = Query(default=None),
    role_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> PaginatedUsersResponse:
    conditions = []
    if keyword:
        like = f"%{keyword.strip()}%"
        conditions.append(or_(User.username.ilike(like), User.email.ilike(like), User.phone.ilike(like)))
    if status:
        conditions.append(User.status == status)
    if role_id:
        conditions.append(User.roles.any(Role.id == role_id))

    count_stmt = select(func.count(User.id))
    list_stmt = select(User).options(*_user_options()).order_by(User.id.desc())
    if conditions:
        count_stmt = count_stmt.where(*conditions)
        list_stmt = list_stmt.where(*conditions)
    total = db.scalar(count_stmt) or 0
    items = db.scalars(list_stmt.offset((page - 1) * page_size).limit(page_size)).unique().all()
    return PaginatedUsersResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/check-username", response_model=UsernameAvailabilityResponse, summary="Check username availability")
def check_username(
    username: str,
    exclude_user_id: int | None = Query(default=None, ge=1),
    _: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> UsernameAvailabilityResponse:
    normalized = validate_username(username)
    statement = select(User).where(User.username == normalized)
    if exclude_user_id:
        statement = statement.where(User.id != exclude_user_id)
    available = db.scalar(statement) is None
    return UsernameAvailabilityResponse(available=available, suggestion=None if available else f"{normalized}_1")


@router.patch("/{user_id}/username", response_model=UserResponse, summary="Update user username")
def update_username(
    user_id: int,
    payload: UpdateUsernameRequest,
    request: Request,
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> User:
    user = _load_user_for_update(db, user_id)
    normalized = validate_username(payload.username)
    exists = db.scalar(select(User).where(User.username == normalized, User.id != user_id))
    if exists is not None:
        raise HTTPException(status_code=400, detail="用户名已存在")
    before_username = user.username
    user.username = normalized
    write_audit_log(
        db,
        actor=current_user,
        action="user.update_username",
        target_type="user",
        target_id=user.id,
        request=request,
        reason=payload.reason,
        detail={"before": before_username, "after": normalized},
    )
    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/roles", response_model=UserResponse, summary="Assign roles to a user")
def assign_roles(
    user_id: int,
    payload: AssignRolesRequest,
    request: Request,
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> User:
    user = _load_user_for_update(db, user_id)
    role_ids = sorted(set(payload.role_ids))
    roles = db.scalars(select(Role).where(Role.id.in_(role_ids)).options(selectinload(Role.permissions))).all()
    if len(roles) != len(role_ids):
        raise HTTPException(status_code=400, detail="存在无效角色")
    before = [role.code for role in user.roles]
    user.roles = list(roles)
    write_audit_log(
        db,
        actor=current_user,
        action="user.assign_roles",
        target_type="user",
        target_id=user.id,
        request=request,
        detail={"before": before, "after": [role.code for role in roles], "mode": "replace"},
    )
    db.commit()
    db.refresh(user)
    return user


@router.post("/roles/batch", response_model=BatchUserRolesResponse, summary="Batch manage user roles")
def batch_manage_user_roles(
    payload: BatchUserRolesRequest,
    request: Request,
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> BatchUserRolesResponse:
    user_ids = sorted(set(payload.user_ids))
    role_ids = sorted(set(payload.role_ids))
    roles = db.scalars(select(Role).where(Role.id.in_(role_ids)).options(selectinload(Role.permissions))).all()
    if len(roles) != len(role_ids):
        raise HTTPException(status_code=400, detail="存在无效角色")
    users = db.scalars(select(User).where(User.id.in_(user_ids)).options(*_user_options())).unique().all()
    if len(users) != len(user_ids):
        raise HTTPException(status_code=400, detail="存在无效用户")
    role_by_id = {role.id: role for role in roles}
    updated_ids: list[int] = []
    for user in users:
        before_role_codes = sorted(role.code for role in user.roles)
        before_ids = {role.id for role in user.roles}
        after_ids = set(before_ids)
        if payload.action == "bind":
            after_ids.update(role_by_id)
        elif payload.action == "unbind":
            after_ids.difference_update(role_by_id)
        else:
            after_ids = set(role_by_id)
        if before_ids == after_ids:
            continue
        retained_roles = {role.id: role for role in user.roles if role.id in after_ids}
        retained_roles.update(role_by_id)
        user.roles = [retained_roles[role_id] for role_id in sorted(after_ids)]
        updated_ids.append(user.id)
        write_audit_log(
            db,
            actor=current_user,
            action=f"user.roles.{payload.action}",
            target_type="user",
            target_id=user.id,
            request=request,
            reason=payload.reason,
            detail={
                "before": before_role_codes,
                "applied_role_ids": role_ids,
                "after": sorted(role.code for role in user.roles),
            },
        )
    db.commit()
    return BatchUserRolesResponse(updated_user_ids=updated_ids, action=payload.action, affected_count=len(updated_ids))


@router.post("/change-password", response_model=UserResponse, summary="Change current user password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> User:
    user = _load_user_for_update(db, current_user.id)
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="原密码校验失败")
    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="两次输入的新密码不一致")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="新密码不能与原密码相同")
    try:
        validate_password_strength(payload.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    user.hashed_password = get_password_hash(payload.new_password)
    policy = _get_or_create_security_policy(db, user)
    policy.password_changed_at = datetime.now(timezone.utc)
    policy.password_expires_at = _security_expire_at()
    policy.must_change_password = False
    policy.password_version += 1
    write_audit_log(
        db,
        actor=user,
        action="user.change_password",
        target_type="user",
        target_id=user.id,
        request=request,
        detail={"password_version": policy.password_version},
    )
    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/force-password-expire", response_model=UserResponse, summary="Force user password expire")
def force_password_expire(
    user_id: int,
    payload: ForcePasswordExpireRequest,
    request: Request,
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> User:
    user = _load_user_for_update(db, user_id)
    policy = _get_or_create_security_policy(db, user)
    policy.must_change_password = True
    policy.password_expires_at = datetime.now(timezone.utc)
    write_audit_log(
        db,
        actor=current_user,
        action="user.force_password_expire",
        target_type="user",
        target_id=user.id,
        request=request,
        reason=payload.reason,
        detail={"must_change_password": True},
    )
    db.commit()
    db.refresh(user)
    return user
