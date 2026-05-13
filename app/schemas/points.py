from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PointsAdjustRequest(BaseModel):
    points_change: int = Field(description="积分变动值，正数为增加，负数为扣减，且不可为 0")
    description: str = Field(min_length=1, max_length=255, description="调整原因说明")


class PointsAdjustResponse(BaseModel):
    customer_id: int
    points: int = Field(description="调整后的可用积分余额")
    detail: str = Field(default="积分调整成功")


class PointsRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    type: Literal["earn", "spend", "adjust"]
    points_change: int
    balance_after: int
    description: str | None = None
    source: str
    created_at: datetime


class PointsRuleItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_key: str = Field(description="规则唯一键，如 order_per_yuan")
    rule_value: str = Field(description="规则值，简单场景下为字符串形式的数值")
    description: str | None = None
    enabled: bool = True
    updated_at: datetime


class PointsRuleUpdateItem(BaseModel):
    rule_key: str = Field(min_length=1, max_length=100, description="规则唯一键")
    rule_value: str = Field(min_length=1, max_length=255, description="规则值，支持数值字符串或 JSON 字符串")
    description: str | None = Field(default=None, max_length=255, description="规则说明")
    enabled: bool = Field(default=True, description="是否启用该规则")


class PointsRuleListResponse(BaseModel):
    items: list[PointsRuleItem]


class PointsRuleBatchUpdateRequest(BaseModel):
    items: list[PointsRuleUpdateItem] = Field(min_length=1, description="批量更新的积分规则列表")


class PointsRuleBatchUpdateResponse(BaseModel):
    items: list[PointsRuleItem]
    detail: str = Field(default="积分规则更新成功")
