from fastapi import APIRouter

from app.utils.component_registry import COMPONENT_REGISTRY

router = APIRouter(prefix="/components", tags=["components"])


@router.get("", summary="Get available page builder components")
def list_components() -> list[dict]:
    return COMPONENT_REGISTRY
