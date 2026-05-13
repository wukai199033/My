from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FormSubmissionCreate(BaseModel):
    page_id: int = Field(description="页面 ID")
    page_slug: str | None = Field(default=None, max_length=255, description="页面 slug，可为空")
    form_id: str | None = Field(default=None, max_length=100, description="表单组件 ID")
    form_title: str | None = Field(default=None, max_length=255, description="表单标题")
    data: dict[str, Any] = Field(default_factory=dict, description="表单提交 JSON 数据")


class FormSubmissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    page_id: int
    page_slug: str | None = None
    form_id: str | None = None
    form_title: str | None = None
    data: dict[str, Any]
    created_at: datetime
