from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.deps import require_permission
from app.models.entities import User
from app.services.object_storage import (
    build_presigned_put_url,
    build_public_url,
    get_object_storage_driver,
    put_binary_object,
)

router = APIRouter(prefix="/uploads", tags=["uploads"])


def build_product_image_upload_credentials() -> dict[str, str]:
    object_key = f"products/{uuid4().hex}.png"
    public_url = build_public_url(object_key)
    if get_object_storage_driver() == "minio":
        upload_url = build_presigned_put_url(object_key)
    else:
        upload_url = f"/api/uploads/product-image/{object_key}?presigned=true"
    return {"object_key": object_key, "upload_url": upload_url, "public_url": public_url}


@router.post("/product-image", summary="Reserve object-storage upload credentials for product images")
def reserve_upload(_: User = Depends(require_permission("product:update"))) -> dict[str, str]:
    return build_product_image_upload_credentials()


@router.put("/product-image/{object_key:path}", summary="Upload a reserved product image when filesystem storage is enabled")
async def upload_reserved_product_image(object_key: str, request: Request) -> dict[str, str]:
    if get_object_storage_driver() == "minio":
        raise HTTPException(status_code=405, detail="Use the presigned upload_url directly when OBJECT_STORAGE_DRIVER=minio")
    if not request.query_params.get("presigned"):
        raise HTTPException(status_code=400, detail="Missing presigned marker")
    if not object_key.startswith("products/"):
        raise HTTPException(status_code=400, detail="Invalid product image object key")

    payload = await request.body()
    if not payload:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    put_binary_object(object_key, payload, request.headers.get("content-type"))
    return {
        "detail": "Product image uploaded",
        "object_key": object_key,
        "public_url": build_public_url(object_key),
    }
