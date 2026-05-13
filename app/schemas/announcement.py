from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AnnouncementLink(BaseModel):
    type: str
    value: str

    @field_validator("type")
    @classmethod
    def validate_type(cls, value: str) -> str:
        if value not in {"page", "url", "phone", "miniProgram"}:
            raise ValueError("link.type is invalid")
        return value


class AnnouncementBase(BaseModel):
    content: str = Field(min_length=1)
    link: AnnouncementLink | None = None
    sort_order: int = 0
    enabled: bool = True


class AnnouncementCreate(AnnouncementBase):
    pass


class AnnouncementUpdate(BaseModel):
    content: str | None = Field(default=None, min_length=1)
    link: AnnouncementLink | None = None
    sort_order: int | None = None
    enabled: bool | None = None


class AnnouncementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    content: str
    link: AnnouncementLink | None = None
    sort_order: int
    enabled: bool
    created_at: datetime
    updated_at: datetime


class AnnouncementReferencePage(BaseModel):
    page_id: int
    page_name: str
    slug: str
    status: str
    sources: list[str]


class AnnouncementReferenceResponse(BaseModel):
    announcement_id: int
    enabled: bool
    can_delete: bool
    references: list[AnnouncementReferencePage]
