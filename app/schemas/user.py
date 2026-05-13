from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    code: str


class PermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    code: str


class UserSecurityPolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    password_changed_at: datetime | None = None
    password_expires_at: datetime | None = None
    must_change_password: bool = False
    password_version: int = 1


class UserRegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: EmailStr
    phone: str | None = None
    password: str = Field(min_length=8, max_length=128)


class UserLoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    email: EmailStr
    phone: str | None = None
    status: str
    is_superuser: bool
    last_login_at: datetime | None = None
    roles: list[RoleResponse] = []
    permissions: list[PermissionResponse] = []
    security_policy: UserSecurityPolicyResponse | None = None


class AssignRolesRequest(BaseModel):
    role_ids: list[int]
