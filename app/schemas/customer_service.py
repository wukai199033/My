from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator


class CustomerServiceConversationCreate(BaseModel):
    visitor_identifier: str | None = Field(default=None, max_length=128)
    customer_id: int | None = None


class CustomerServiceMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    message_type: str = Field(default="text", pattern="^(text|image)$")
    client_message_id: str | None = Field(default=None, min_length=1, max_length=128)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("消息内容不能为空")
        return normalized


class CustomerServiceAssignRequest(BaseModel):
    assigned_to: int | None = Field(default=None, description="客服人员用户 ID，传 null 表示取消指派")


class CustomerServiceSettingsUpdate(BaseModel):
    working_hours: str = Field(min_length=1, max_length=255)
    welcome_message: str = Field(min_length=1, max_length=5000)
    offline_message: str | None = Field(default=None, max_length=5000)


class CustomerServiceStaffProfileUpdate(BaseModel):
    username: str = Field(min_length=2, max_length=50)


class CustomerServiceStaffProfileResponse(BaseModel):
    user_id: int
    username: str
    avatar_url: str | None = None


class CustomerServiceMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    sender_type: str
    sender_id: int | None = None
    sender_name: str
    sender_avatar_url: str | None = None
    content: str
    message_type: str
    created_at: datetime
    is_read: bool


class CustomerServiceConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int | None = None
    visitor_identifier: str
    customer_name: str
    customer_avatar_url: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime
    last_message_at: datetime | None = None
    unread_count: int
    assigned_to: int | None = None
    assigned_to_name: str | None = None
    assigned_to_avatar_url: str | None = None
    last_message_preview: str | None = None


class CustomerServiceSettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    working_hours: str
    welcome_message: str
    offline_message: str | None = None
    updated_at: datetime
    updated_by: int | None = None


class CustomerServiceAvailabilityResponse(BaseModel):
    online: bool
    active_staff_count: int
    working_hours: str
    message: str


class CustomerServiceUnreadSummaryResponse(BaseModel):
    total_unread: int = Field(ge=0)
    unread_conversation_count: int = Field(ge=0)
    by_conversation: dict[str, int] = Field(default_factory=dict)
    updated_at: datetime


class CustomerServiceWebSocketMessage(BaseModel):
    type: str = Field(pattern="^(message|ping|sync)$")
    content: str = Field(default="", max_length=5000)
    message_type: str = Field(default="text", pattern="^(text|image)$")
    sender_type: str = Field(default="customer", pattern="^(customer|staff)$")
    client_message_id: str | None = Field(default=None, min_length=1, max_length=128)
    last_message_id: int | None = Field(default=None, ge=0)

    @field_validator("content")
    @classmethod
    def validate_ws_content(cls, value: str, info: ValidationInfo) -> str:
        normalized = value.strip()
        if info.data.get("type") == "message" and not normalized:
            raise ValueError("消息内容不能为空")
        return normalized
