from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_permission
from app.models.entities import User
from app.schemas.logistics import LogisticsApiConfigResponse, LogisticsApiConfigUpdate
from app.services.logistics_integration import get_logistics_api_config, upsert_logistics_api_config


router = APIRouter(prefix="/settings/logistics-api", tags=["logistics-settings"])


@router.get("", response_model=LogisticsApiConfigResponse | None, summary="获取物流 API 配置")
def get_logistics_api_settings(
    provider: str | None = None,
    _: User = Depends(require_permission("logistics:read")),
    db: Session = Depends(get_db),
) -> LogisticsApiConfigResponse | None:
    config = get_logistics_api_config(db, provider=provider)
    if config is None:
        return None
    return LogisticsApiConfigResponse.model_validate(config)


@router.put("", response_model=LogisticsApiConfigResponse, summary="保存物流 API 配置")
def update_logistics_api_settings(
    payload: LogisticsApiConfigUpdate,
    current_user: User = Depends(require_permission("logistics:update")),
    db: Session = Depends(get_db),
) -> LogisticsApiConfigResponse:
    config = upsert_logistics_api_config(db, payload=payload, updated_by=current_user.id)
    return LogisticsApiConfigResponse.model_validate(config)
