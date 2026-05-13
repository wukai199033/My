from __future__ import annotations

from fastapi import APIRouter

from app.schemas.region import RegionNodeResponse
from app.services.regions import get_region_tree

router = APIRouter(prefix="/regions", tags=["regions"])


@router.get("", response_model=list[RegionNodeResponse], summary="获取省市区三级数据")
def list_regions() -> list[dict]:
    return get_region_tree()
