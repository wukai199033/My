from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import PermissionResponse, RoleResponse, UserResponse, UserSecurityPolicyResponse


class PaginatedUsersResponse(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    page_size: int


class UsernameAvailabilityResponse(BaseModel):
    available: bool
    suggestion: str | None = None


class UpdateUsernameRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    reason: str | None = Field(default=None, max_length=255)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class ForcePasswordExpireRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class BatchUserRolesRequest(BaseModel):
    user_ids: list[int] = Field(min_length=1)
    role_ids: list[int] = Field(min_length=1)
    action: Literal["bind", "unbind", "replace"]
    reason: str | None = Field(default=None, max_length=255)


class BatchUserRolesResponse(BaseModel):
    updated_user_ids: list[int]
    action: Literal["bind", "unbind", "replace"]
    affected_count: int


class RolePayload(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    code: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=255)


class PermissionCatalogResponse(PermissionResponse):
    resource_type: str
    module: str
    description: str | None = None


class RoleDetailResponse(RoleResponse):
    model_config = ConfigDict(from_attributes=True)
    permissions: list[PermissionCatalogResponse] = []
    user_count: int = 0
    description: str | None = None
    is_system: bool = False


class AssignRolePermissionsRequest(BaseModel):
    permission_codes: list[str]
    reason: str | None = Field(default=None, max_length=255)


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    actor_id: int | None = None
    actor_username: str | None = None
    action: str
    target_type: str
    target_id: str | None = None
    ip_address: str | None = None
    reason: str | None = None
    detail: dict | None = None
    created_at: datetime


class UserSecurityOverviewResponse(BaseModel):
    user: UserResponse
    security_policy: UserSecurityPolicyResponse | None = None
