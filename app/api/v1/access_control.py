from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_db, require_superuser
from app.models.entities import AuditLog, Permission, Role, User
from app.schemas.access_control import (
    AssignRolePermissionsRequest,
    AuditLogResponse,
    PermissionCatalogResponse,
    RoleDetailResponse,
    RolePayload,
)
from app.services.access_control import permission_metadata
from app.services.audit_logs import write_audit_log

router = APIRouter(tags=["access-control"])


def _role_options():
    return (selectinload(Role.permissions), selectinload(Role.users))


def _to_permission_response(permission: Permission) -> PermissionCatalogResponse:
    metadata = permission_metadata(permission.code)
    return PermissionCatalogResponse(
        id=permission.id,
        name=permission.name,
        code=permission.code,
        resource_type=metadata.resource_type,
        module=metadata.module,
        description=metadata.description,
    )


def _to_role_response(role: Role) -> RoleDetailResponse:
    return RoleDetailResponse(
        id=role.id,
        name=role.name,
        code=role.code,
        permissions=[_to_permission_response(permission) for permission in sorted(role.permissions, key=lambda item: item.code)],
        user_count=len(role.users),
        description="系统内置管理员角色" if role.code == "admin" else None,
        is_system=role.code == "admin",
    )


@router.get("/roles", response_model=list[RoleDetailResponse], summary="List roles")
def list_roles(_: User = Depends(require_superuser), db: Session = Depends(get_db)) -> list[RoleDetailResponse]:
    roles = db.scalars(select(Role).options(*_role_options()).order_by(Role.id.asc())).unique().all()
    return [_to_role_response(role) for role in roles]


@router.post("/roles", response_model=RoleDetailResponse, summary="Create role")
def create_role(
    payload: RolePayload,
    request: Request,
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> RoleDetailResponse:
    existing = db.scalar(select(Role).where((Role.name == payload.name.strip()) | (Role.code == payload.code.strip())))
    if existing is not None:
        raise HTTPException(status_code=400, detail="角色名称或编码已存在")
    role = Role(name=payload.name.strip(), code=payload.code.strip())
    db.add(role)
    write_audit_log(
        db,
        actor=current_user,
        action="role.create",
        target_type="role",
        target_id=payload.code.strip(),
        request=request,
        detail={"name": role.name, "code": role.code, "description": payload.description},
    )
    db.commit()
    db.refresh(role)
    db.refresh(role, attribute_names=["permissions", "users"])
    return _to_role_response(role)


@router.patch("/roles/{role_id}", response_model=RoleDetailResponse, summary="Update role")
def update_role(
    role_id: int,
    payload: RolePayload,
    request: Request,
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> RoleDetailResponse:
    role = db.scalars(select(Role).where(Role.id == role_id).options(*_role_options()).with_for_update()).first()
    if role is None:
        raise HTTPException(status_code=404, detail="角色不存在")
    if role.code == "admin":
        raise HTTPException(status_code=400, detail="系统管理员角色不允许编辑")
    existing = db.scalar(select(Role).where((Role.name == payload.name.strip()) | (Role.code == payload.code.strip()), Role.id != role_id))
    if existing is not None:
        raise HTTPException(status_code=400, detail="角色名称或编码已存在")
    before = {"name": role.name, "code": role.code}
    role.name = payload.name.strip()
    role.code = payload.code.strip()
    write_audit_log(
        db,
        actor=current_user,
        action="role.update",
        target_type="role",
        target_id=role.id,
        request=request,
        detail={"before": before, "after": {"name": role.name, "code": role.code}, "description": payload.description},
    )
    db.commit()
    db.refresh(role)
    return _to_role_response(role)


@router.delete("/roles/{role_id}", summary="Delete role")
def delete_role(
    role_id: int,
    request: Request,
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    role = db.scalars(select(Role).where(Role.id == role_id).options(*_role_options()).with_for_update()).first()
    if role is None:
        raise HTTPException(status_code=404, detail="角色不存在")
    if role.code == "admin":
        raise HTTPException(status_code=400, detail="系统管理员角色不允许删除")
    if role.users:
        raise HTTPException(status_code=400, detail="角色仍绑定用户，无法删除")
    write_audit_log(
        db,
        actor=current_user,
        action="role.delete",
        target_type="role",
        target_id=role.id,
        request=request,
        detail={"name": role.name, "code": role.code},
    )
    db.delete(role)
    db.commit()
    return {"detail": "角色已删除"}


@router.post("/roles/{role_id}/permissions", response_model=RoleDetailResponse, summary="Assign role permissions")
def assign_role_permissions(
    role_id: int,
    payload: AssignRolePermissionsRequest,
    request: Request,
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> RoleDetailResponse:
    role = db.scalars(select(Role).where(Role.id == role_id).options(*_role_options()).with_for_update()).first()
    if role is None:
        raise HTTPException(status_code=404, detail="角色不存在")
    permission_codes = sorted(set(payload.permission_codes))
    permissions = db.scalars(select(Permission).where(Permission.code.in_(permission_codes))).all()
    if len(permissions) != len(permission_codes):
        raise HTTPException(status_code=400, detail="存在无效权限")
    before = sorted(permission.code for permission in role.permissions)
    role.permissions = list(sorted(permissions, key=lambda item: item.code))
    write_audit_log(
        db,
        actor=current_user,
        action="role.assign_permissions",
        target_type="role",
        target_id=role.id,
        request=request,
        reason=payload.reason,
        detail={"before": before, "after": sorted(permission.code for permission in role.permissions)},
    )
    db.commit()
    db.refresh(role)
    return _to_role_response(role)


@router.get("/permissions", response_model=list[PermissionCatalogResponse], summary="List permission catalog")
def list_permissions(
    resource_type: str | None = Query(default=None),
    module: str | None = Query(default=None),
    _: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> list[PermissionCatalogResponse]:
    permissions = db.scalars(select(Permission).order_by(Permission.code.asc())).all()
    items = [_to_permission_response(permission) for permission in permissions]
    if resource_type:
        items = [item for item in items if item.resource_type == resource_type]
    if module:
        items = [item for item in items if item.module == module]
    return items


@router.get("/audit-logs", response_model=list[AuditLogResponse], summary="List audit logs")
def list_audit_logs(
    target_type: str | None = Query(default=None),
    action: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_superuser),
    db: Session = Depends(get_db),
) -> list[AuditLog]:
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    if target_type:
        stmt = stmt.where(AuditLog.target_type == target_type)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if keyword:
        like = f"%{keyword.strip()}%"
        stmt = stmt.where(
            (AuditLog.actor_username.ilike(like))
            | (AuditLog.target_id.ilike(like))
            | (AuditLog.reason.ilike(like))
        )
    return db.scalars(stmt).all()
