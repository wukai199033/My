from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin_user
from app.models.entities import User
from app.schemas.points import (
    PointsRuleBatchUpdateRequest,
    PointsRuleBatchUpdateResponse,
    PointsRuleItem,
    PointsRuleListResponse,
)
from app.services.points import list_points_rules, update_points_rules

router = APIRouter(prefix="/settings/points-rules", tags=["points-rules"])


@router.get(
    "",
    response_model=PointsRuleListResponse,
    summary="Get points rules",
    description="获取积分规则列表，若默认规则不存在会自动补齐。",
)
def get_points_rules(
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> PointsRuleListResponse:
    items = [PointsRuleItem.model_validate(rule) for rule in list_points_rules(db)]
    return PointsRuleListResponse(items=items)


@router.put(
    "",
    response_model=PointsRuleBatchUpdateResponse,
    summary="Batch update points rules",
    description="批量更新积分规则，支持修改默认规则，也支持新增后续扩展规则。",
)
def put_points_rules(
    payload: PointsRuleBatchUpdateRequest,
    _: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> PointsRuleBatchUpdateResponse:
    items = update_points_rules(db, [item.model_dump() for item in payload.items])
    return PointsRuleBatchUpdateResponse(items=[PointsRuleItem.model_validate(rule) for rule in items])
