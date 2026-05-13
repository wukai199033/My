from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MemberLevelBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=50, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    icon: str | None = Field(default=None, max_length=255)
    min_points: int = Field(default=0, ge=0)
    sort_order: int = Field(default=0, ge=0, le=9999)
    is_default: bool = False
    enabled: bool = True


class MemberLevelCreate(MemberLevelBase):
    pass


class MemberLevelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    code: str | None = Field(default=None, min_length=1, max_length=50, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    icon: str | None = Field(default=None, max_length=255)
    min_points: int | None = Field(default=None, ge=0)
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    is_default: bool | None = None
    enabled: bool | None = None


class MemberLevelResponse(MemberLevelBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None


class MemberLevelOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    icon: str | None = None
