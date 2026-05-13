from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_active_user, require_permission
from app.core.cache import get_json, set_json
from app.models.entities import PaymentChannel, PaymentProviderConfig, User
from app.schemas.pagination import PaginatedResponse
from app.schemas.payment_config import (
    ActivatePaymentConfigRequest,
    PaymentConfigCreate,
    PaymentConfigResponse,
    PaymentConfigUpdate,
    PaymentCredentialAssetEntry,
    PaymentCredentialAssetListResponse,
    PaymentCredentialAssetVersion,
    PaymentCredentialBindUploadRequest,
    PaymentCredentialBindUploadResponse,
    PaymentCredentialDeleteResponse,
    PaymentCredentialUploadReservationRequest,
    PaymentCredentialUploadReservationResponse,
    PaymentCredentialUploadResponse,
)
from app.services.object_storage import build_presigned_put_url, get_object_storage_driver, get_text_object, put_text_object
from app.services.payment_crypto import (
    build_object_uri,
    delete_object_asset,
    encrypt_secret_value,
    encrypt_sensitive_mapping,
    mask_sensitive_mapping,
    write_secret_asset,
    write_secret_asset_by_key,
)
from app.utils.pagination import apply_sorting, paginate_query

router = APIRouter(prefix="/payment-configs", tags=["payment-configs"])

UPLOAD_FIELD_TO_MODEL_ATTR = {
    "api_key": "api_key",
    "private_key": "private_key",
    "public_key": "public_key",
}
UPLOAD_FIELD_TO_EXTRA_KEY = {
    "wechat_api_v3_key": "api_v3_key",
    "wechat_merchant_serial_no": "merchant_serial_no",
    "wechat_platform_serial_no": "platform_serial_no",
    "wechat_private_key_path": "private_key_path",
    "wechat_platform_public_key_path": "public_key_path",
    "alipay_private_key_path": "private_key_path",
    "alipay_public_key_path": "public_key_path",
}
OBJECT_STORAGE_ELIGIBLE_FIELDS = {"private_key", "public_key", "wechat_private_key_path", "wechat_platform_public_key_path", "alipay_private_key_path", "alipay_public_key_path"}
UPLOAD_RESERVATION_TTL_SECONDS = 900


def _serialize_config(config: PaymentProviderConfig) -> PaymentConfigResponse:
    return PaymentConfigResponse(
        id=config.id,
        channel=config.channel,
        merchant_name=config.merchant_name,
        merchant_id=config.merchant_id,
        app_id=config.app_id,
        callback_url=config.callback_url,
        is_sandbox=config.is_sandbox,
        is_active=config.is_active,
        extra_config=mask_sensitive_mapping(config.extra_config),
    )


def _upload_reservation_cache_key(upload_token: str) -> str:
    return f"payment-config-upload:{upload_token}"


def _build_pending_upload_object_key(config: PaymentProviderConfig, file_name: str) -> str:
    suffix = Path(file_name).suffix or ".pem"
    return f"_pending/payment-configs/{config.channel.value}/{config.merchant_id}/{uuid4().hex}{suffix}"


def _get_current_object_uri(config: PaymentProviderConfig, field_name: str) -> str | None:
    extra_config = dict(config.extra_config or {})
    if field_name in UPLOAD_FIELD_TO_MODEL_ATTR:
        if field_name == "private_key":
            return extra_config.get("private_key_path") or extra_config.get("private_key_path")
        if field_name == "public_key":
            return extra_config.get("public_key_path") or extra_config.get("public_key_path")
        return extra_config.get(f"{field_name}_path")
    if field_name in UPLOAD_FIELD_TO_EXTRA_KEY:
        return extra_config.get(UPLOAD_FIELD_TO_EXTRA_KEY[field_name])
    return None


def _activate_asset_version(
    extra_config: dict,
    *,
    field_name: str,
    object_key: str,
    object_uri: str,
    file_name: str | None,
) -> dict:
    versions_by_field = dict(extra_config.get("asset_versions") or {})
    field_versions = [dict(item) for item in versions_by_field.get(field_name, [])]
    for item in field_versions:
        item["is_active"] = False
    field_versions.append(
        {
            "version": len(field_versions) + 1,
            "object_key": object_key,
            "object_uri": object_uri,
            "file_name": file_name,
            "is_active": True,
        }
    )
    versions_by_field[field_name] = field_versions
    extra_config["asset_versions"] = versions_by_field
    return extra_config


def _deactivate_asset_versions(extra_config: dict, *, field_name: str) -> dict:
    versions_by_field = dict(extra_config.get("asset_versions") or {})
    field_versions = [dict(item) for item in versions_by_field.get(field_name, [])]
    for item in field_versions:
        item["is_active"] = False
    if field_versions:
        versions_by_field[field_name] = field_versions
        extra_config["asset_versions"] = versions_by_field
    return extra_config


def _clear_object_asset_binding(config: PaymentProviderConfig, *, field_name: str) -> tuple[str | None, str | None]:
    extra_config = dict(config.extra_config or {})
    upload_meta = dict(extra_config.get("uploaded_files") or {})
    deleted_meta = upload_meta.pop(field_name, None)
    deleted_object_key = deleted_meta.get("object_key") if deleted_meta else None
    deleted_object_uri = _get_current_object_uri(config, field_name)

    if field_name in UPLOAD_FIELD_TO_MODEL_ATTR:
        extra_config.pop(f"{field_name}_path", None)
        if field_name == "private_key":
            extra_config.pop("private_key_path", None)
        if field_name == "public_key":
            extra_config.pop("public_key_path", None)
        setattr(config, UPLOAD_FIELD_TO_MODEL_ATTR[field_name], None)
    elif field_name in UPLOAD_FIELD_TO_EXTRA_KEY:
        extra_config.pop(UPLOAD_FIELD_TO_EXTRA_KEY[field_name], None)
    else:
        raise HTTPException(status_code=400, detail="Unsupported credential field_name")

    if upload_meta:
        extra_config["uploaded_files"] = upload_meta
    else:
        extra_config.pop("uploaded_files", None)
    extra_config = _deactivate_asset_versions(extra_config, field_name=field_name)
    config.extra_config = extra_config or None
    return deleted_object_uri, deleted_object_key


def _bind_object_asset(
    config: PaymentProviderConfig,
    *,
    field_name: str,
    object_key: str,
    object_uri: str,
    file_name: str | None,
) -> None:
    extra_config = dict(config.extra_config or {})
    extra_config = _activate_asset_version(
        extra_config,
        field_name=field_name,
        object_key=object_key,
        object_uri=object_uri,
        file_name=file_name,
    )
    if field_name in UPLOAD_FIELD_TO_MODEL_ATTR:
        extra_config[f"{field_name}_path"] = object_uri
        if field_name == "private_key":
            extra_config["private_key_path"] = object_uri
        if field_name == "public_key":
            extra_config["public_key_path"] = object_uri
        setattr(config, UPLOAD_FIELD_TO_MODEL_ATTR[field_name], None)
        upload_meta = dict(extra_config.get("uploaded_files") or {})
        upload_meta[field_name] = {"file_name": file_name, "object_key": object_key}
        extra_config["uploaded_files"] = upload_meta
        config.extra_config = extra_config
        return

    if field_name in UPLOAD_FIELD_TO_EXTRA_KEY:
        extra_config[UPLOAD_FIELD_TO_EXTRA_KEY[field_name]] = object_uri
        upload_meta = dict(extra_config.get("uploaded_files") or {})
        upload_meta[field_name] = {"file_name": file_name, "object_key": object_key}
        extra_config["uploaded_files"] = upload_meta
        config.extra_config = extra_config
        return

    raise HTTPException(status_code=400, detail="Unsupported credential field_name")


@router.get("", response_model=PaginatedResponse[PaymentConfigResponse], summary="List merchant payment configs")
def list_payment_configs(
    channel: PaymentChannel | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    _: User = Depends(require_permission("payment_config:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[PaymentConfigResponse]:
    stmt = select(PaymentProviderConfig)
    if channel is not None:
        stmt = stmt.where(PaymentProviderConfig.channel == channel)
    if is_active is not None:
        stmt = stmt.where(PaymentProviderConfig.is_active == is_active)
    stmt = apply_sorting(stmt, PaymentProviderConfig, sort_by, sort_order, {"id", "channel", "merchant_name", "is_active"})
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(items=[_serialize_config(item) for item in items], total=total, page=page, page_size=page_size)


@router.post("", response_model=PaymentConfigResponse, summary="Create and bind a merchant payment config")
def create_payment_config(
    payload: PaymentConfigCreate,
    current_user: User = Depends(require_permission("payment_config:create")),
    db: Session = Depends(get_db),
) -> PaymentConfigResponse:
    existing = db.scalar(
        select(PaymentProviderConfig).where(
            PaymentProviderConfig.channel == payload.channel,
            PaymentProviderConfig.merchant_id == payload.merchant_id,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Payment config already exists for this channel and merchant")
    if payload.is_active:
        for config in db.scalars(select(PaymentProviderConfig).where(PaymentProviderConfig.channel == payload.channel)).all():
            config.is_active = False
    payload_data = payload.model_dump(mode="json")
    payload_data["api_key"] = encrypt_secret_value(payload_data.get("api_key"))
    payload_data["private_key"] = encrypt_secret_value(payload_data.get("private_key"))
    payload_data["public_key"] = encrypt_secret_value(payload_data.get("public_key"))
    payload_data["extra_config"] = encrypt_sensitive_mapping(payload_data.get("extra_config"))
    config = PaymentProviderConfig(**payload_data, created_by=current_user.id)
    db.add(config)
    db.commit()
    db.refresh(config)
    return _serialize_config(config)


@router.get("/{config_id}", response_model=PaymentConfigResponse, summary="Get payment config details")
def get_payment_config(
    config_id: int,
    _: User = Depends(require_permission("payment_config:read")),
    db: Session = Depends(get_db),
) -> PaymentConfigResponse:
    config = db.get(PaymentProviderConfig, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="Payment config not found")
    return _serialize_config(config)


@router.patch("/{config_id}", response_model=PaymentConfigResponse, summary="Update payment config")
def update_payment_config(
    config_id: int,
    payload: PaymentConfigUpdate,
    _: User = Depends(require_permission("payment_config:update")),
    db: Session = Depends(get_db),
) -> PaymentConfigResponse:
    config = db.get(PaymentProviderConfig, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="Payment config not found")

    updates = payload.model_dump(exclude_unset=True, mode="json")
    if updates.get("merchant_id") is not None:
        duplicate = db.scalar(
            select(PaymentProviderConfig).where(
                PaymentProviderConfig.channel == config.channel,
                PaymentProviderConfig.merchant_id == updates["merchant_id"],
                PaymentProviderConfig.id != config.id,
            )
        )
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Payment config already exists for this channel and merchant")
    if updates.get("is_active") is True:
        for sibling in db.scalars(
            select(PaymentProviderConfig).where(
                PaymentProviderConfig.channel == config.channel,
                PaymentProviderConfig.id != config.id,
            )
        ).all():
            sibling.is_active = False
    if "api_key" in updates:
        updates["api_key"] = encrypt_secret_value(updates["api_key"])
    if "private_key" in updates:
        updates["private_key"] = encrypt_secret_value(updates["private_key"])
    if "public_key" in updates:
        updates["public_key"] = encrypt_secret_value(updates["public_key"])
    if "extra_config" in updates:
        updates["extra_config"] = encrypt_sensitive_mapping(updates["extra_config"])
    for key, value in updates.items():
        setattr(config, key, value)
    db.commit()
    db.refresh(config)
    return _serialize_config(config)


@router.post("/{config_id}/activate", response_model=PaymentConfigResponse, summary="Activate a payment config")
def activate_payment_config(
    config_id: int,
    payload: ActivatePaymentConfigRequest,
    _: User = Depends(require_permission("payment_config:update")),
    db: Session = Depends(get_db),
) -> PaymentConfigResponse:
    config = db.get(PaymentProviderConfig, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="Payment config not found")
    for sibling in db.scalars(select(PaymentProviderConfig).where(PaymentProviderConfig.channel == config.channel)).all():
        sibling.is_active = sibling.id == config.id and payload.is_active
    db.commit()
    db.refresh(config)
    return _serialize_config(config)


@router.delete("/{config_id}", response_model=dict[str, str], summary="Delete a payment config")
def delete_payment_config(
    config_id: int,
    _: User = Depends(require_permission("payment_config:delete")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    config = db.get(PaymentProviderConfig, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="Payment config not found")
    db.delete(config)
    db.commit()
    return {"detail": "Payment config deleted"}


@router.post(
    "/{config_id}/credentials",
    response_model=PaymentCredentialUploadResponse,
    summary="Upload encrypted payment credentials or certificate text",
)
async def upload_payment_credential(
    config_id: int,
    field_name: str = Form(..., description="api_key | private_key | public_key | wechat_api_v3_key | wechat_merchant_serial_no | wechat_platform_serial_no | wechat_private_key_path | wechat_platform_public_key_path | alipay_private_key_path | alipay_public_key_path"),
    storage_mode: str = Form(default="db", description="db | object"),
    secret_text: str | None = Form(default=None),
    secret_file: UploadFile | None = File(default=None),
    _: User = Depends(require_permission("payment_config:update")),
    db: Session = Depends(get_db),
) -> PaymentCredentialUploadResponse:
    config = db.get(PaymentProviderConfig, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="Payment config not found")
    if not secret_text and secret_file is None:
        raise HTTPException(status_code=400, detail="secret_text or secret_file is required")

    raw_text = secret_text
    file_name = None
    if secret_file is not None:
        raw_text = (await secret_file.read()).decode("utf-8").strip()
        file_name = secret_file.filename
    if not raw_text:
        raise HTTPException(status_code=400, detail="Uploaded credential content is empty")
    if storage_mode not in {"db", "object"}:
        raise HTTPException(status_code=400, detail="Unsupported storage_mode")

    object_key = None
    object_uri = None
    if storage_mode == "object":
        if field_name not in OBJECT_STORAGE_ELIGIBLE_FIELDS:
            raise HTTPException(status_code=400, detail="This credential field does not support object storage mode")
        object_prefix = f"payments/{config.channel.value}/{config.merchant_id}"
        object_key, object_uri = write_secret_asset(object_prefix=object_prefix, file_name=file_name or f"{field_name}.pem", plaintext=raw_text)

    if field_name in UPLOAD_FIELD_TO_MODEL_ATTR:
        if storage_mode == "object":
            _bind_object_asset(config, field_name=field_name, object_key=object_key or "", object_uri=object_uri or "", file_name=file_name)
        else:
            setattr(config, UPLOAD_FIELD_TO_MODEL_ATTR[field_name], encrypt_secret_value(raw_text))
    elif field_name in UPLOAD_FIELD_TO_EXTRA_KEY:
        if storage_mode == "object":
            _bind_object_asset(config, field_name=field_name, object_key=object_key or "", object_uri=object_uri or "", file_name=file_name)
        else:
            extra_config = dict(config.extra_config or {})
            extra_config[UPLOAD_FIELD_TO_EXTRA_KEY[field_name]] = encrypt_secret_value(raw_text)
            upload_meta = dict(extra_config.get("uploaded_files") or {})
            if file_name:
                upload_meta[field_name] = {"file_name": file_name, "object_key": object_key}
                extra_config["uploaded_files"] = upload_meta
            config.extra_config = extra_config
    else:
        raise HTTPException(status_code=400, detail="Unsupported credential field_name")

    db.commit()
    return PaymentCredentialUploadResponse(
        config_id=config.id,
        updated_field=field_name,
        storage_mode=storage_mode,
        file_name=file_name,
        object_key=object_key,
        object_uri=object_uri,
        detail="Credential stored in encrypted form" if storage_mode == "db" else "Credential uploaded as encrypted object asset",
    )


@router.post(
    "/{config_id}/credentials/reserve-upload",
    response_model=PaymentCredentialUploadReservationResponse,
    summary="Reserve a presigned-style upload for payment credential assets",
)
def reserve_payment_credential_upload(
    config_id: int,
    payload: PaymentCredentialUploadReservationRequest,
    _: User = Depends(require_permission("payment_config:update")),
    db: Session = Depends(get_db),
) -> PaymentCredentialUploadReservationResponse:
    config = db.get(PaymentProviderConfig, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="Payment config not found")
    if payload.field_name not in OBJECT_STORAGE_ELIGIBLE_FIELDS:
        raise HTTPException(status_code=400, detail="This credential field does not support object storage mode")

    suffix = Path(payload.file_name).suffix or ".pem"
    final_object_key = f"payments/{config.channel.value}/{config.merchant_id}/{uuid4().hex}{suffix}"
    final_object_uri = build_object_uri(final_object_key)
    pending_object_key = _build_pending_upload_object_key(config, payload.file_name)
    upload_token = uuid4().hex
    storage_driver = get_object_storage_driver()
    set_json(
        _upload_reservation_cache_key(upload_token),
        {
            "config_id": config.id,
            "field_name": payload.field_name,
            "file_name": payload.file_name,
            "pending_object_key": pending_object_key,
            "object_key": final_object_key,
            "object_uri": final_object_uri,
            "status": "reserved",
            "storage_driver": storage_driver,
        },
        ttl_seconds=UPLOAD_RESERVATION_TTL_SECONDS,
    )
    if storage_driver == "minio":
        upload_url = build_presigned_put_url(pending_object_key, expires_seconds=UPLOAD_RESERVATION_TTL_SECONDS)
    else:
        upload_url = f"/api/payment-configs/assets/{upload_token}?presigned=true"
    return PaymentCredentialUploadReservationResponse(
        config_id=config.id,
        field_name=payload.field_name,
        file_name=payload.file_name,
        object_key=final_object_key,
        object_uri=final_object_uri,
        upload_token=upload_token,
        upload_method="PUT",
        upload_url=upload_url,
        expires_in_seconds=UPLOAD_RESERVATION_TTL_SECONDS,
        detail="Upload raw certificate or key text with PUT, then call bind-upload to import and attach it to the payment config",
    )


@router.put("/assets/{upload_token}", summary="Upload raw content to a reserved payment credential asset")
async def upload_reserved_payment_asset(upload_token: str, request: Request) -> dict[str, str]:
    if get_object_storage_driver() == "minio":
        raise HTTPException(status_code=405, detail="Use the presigned upload_url directly when OBJECT_STORAGE_DRIVER=minio")

    cache_key = _upload_reservation_cache_key(upload_token)
    reservation = get_json(cache_key)
    if reservation is None:
        raise HTTPException(status_code=404, detail="Upload reservation not found or expired")

    raw_text = (await request.body()).decode("utf-8").strip()
    if not raw_text:
        raise HTTPException(status_code=400, detail="Uploaded credential content is empty")

    put_text_object(reservation["pending_object_key"], raw_text)
    reservation["status"] = "uploaded"
    set_json(cache_key, reservation, ttl_seconds=UPLOAD_RESERVATION_TTL_SECONDS)
    return {
        "detail": "Reserved payment asset uploaded",
        "object_key": reservation["pending_object_key"],
        "object_uri": build_object_uri(reservation["pending_object_key"]),
    }


@router.post(
    "/{config_id}/credentials/bind-upload",
    response_model=PaymentCredentialBindUploadResponse,
    summary="Bind a previously uploaded payment credential asset",
)
def bind_uploaded_payment_credential(
    config_id: int,
    payload: PaymentCredentialBindUploadRequest,
    _: User = Depends(require_permission("payment_config:update")),
    db: Session = Depends(get_db),
) -> PaymentCredentialBindUploadResponse:
    config = db.get(PaymentProviderConfig, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="Payment config not found")

    cache_key = _upload_reservation_cache_key(payload.upload_token)
    reservation = get_json(cache_key)
    if reservation is None:
        raise HTTPException(status_code=404, detail="Upload reservation not found or expired")
    if reservation.get("storage_driver") != get_object_storage_driver():
        raise HTTPException(status_code=409, detail="Upload reservation storage driver no longer matches current configuration")
    if reservation.get("config_id") != config.id or reservation.get("field_name") != payload.field_name:
        raise HTTPException(status_code=400, detail="Upload reservation does not match this config or field")
    if reservation.get("storage_driver") != "minio" and reservation.get("status") != "uploaded":
        raise HTTPException(status_code=409, detail="Credential asset has not been uploaded yet")

    try:
        raw_text = get_text_object(reservation["pending_object_key"]).strip()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=409, detail="Credential asset has not been uploaded yet") from exc
    if not raw_text:
        raise HTTPException(status_code=409, detail="Uploaded credential asset is empty")

    object_uri = write_secret_asset_by_key(object_key=reservation["object_key"], plaintext=raw_text)

    _bind_object_asset(
        config,
        field_name=payload.field_name,
        object_key=reservation["object_key"],
        object_uri=object_uri,
        file_name=reservation.get("file_name"),
    )
    delete_object_asset(build_object_uri(reservation["pending_object_key"]))
    db.commit()

    reservation["status"] = "bound"
    reservation["object_uri"] = object_uri
    set_json(cache_key, reservation, ttl_seconds=UPLOAD_RESERVATION_TTL_SECONDS)
    return PaymentCredentialBindUploadResponse(
        config_id=config.id,
        updated_field=payload.field_name,
        storage_mode="object",
        object_key=reservation["object_key"],
        object_uri=reservation["object_uri"],
        detail="Uploaded credential asset bound to payment config",
    )


@router.get(
    "/{config_id}/credentials/assets",
    response_model=PaymentCredentialAssetListResponse,
    summary="List payment credential object assets and version history",
)
def list_payment_credential_assets(
    config_id: int,
    _: User = Depends(require_permission("payment_config:read")),
    db: Session = Depends(get_db),
) -> PaymentCredentialAssetListResponse:
    config = db.get(PaymentProviderConfig, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="Payment config not found")

    extra_config = dict(config.extra_config or {})
    upload_meta = dict(extra_config.get("uploaded_files") or {})
    versions_by_field = dict(extra_config.get("asset_versions") or {})
    asset_fields = sorted(set(upload_meta) | set(versions_by_field))
    assets: list[PaymentCredentialAssetEntry] = []
    for field_name in asset_fields:
        current_object_uri = _get_current_object_uri(config, field_name)
        current_meta = dict(upload_meta.get(field_name) or {})
        versions = [
            PaymentCredentialAssetVersion(
                version=item["version"],
                object_key=item["object_key"],
                object_uri=item["object_uri"],
                file_name=item.get("file_name"),
                is_active=bool(item.get("is_active")),
            )
            for item in versions_by_field.get(field_name, [])
        ]
        assets.append(
            PaymentCredentialAssetEntry(
                field_name=field_name,
                current_object_key=current_meta.get("object_key"),
                current_object_uri=current_object_uri,
                file_name=current_meta.get("file_name"),
                versions=versions,
            )
        )
    return PaymentCredentialAssetListResponse(config_id=config.id, assets=assets)


@router.delete(
    "/{config_id}/credentials/assets/{field_name}",
    response_model=PaymentCredentialDeleteResponse,
    summary="Unbind or delete a payment credential object asset",
)
def delete_payment_credential_asset(
    config_id: int,
    field_name: str,
    delete_file: bool = Query(default=False),
    _: User = Depends(require_permission("payment_config:update")),
    db: Session = Depends(get_db),
) -> PaymentCredentialDeleteResponse:
    config = db.get(PaymentProviderConfig, config_id)
    if config is None:
        raise HTTPException(status_code=404, detail="Payment config not found")
    if field_name not in OBJECT_STORAGE_ELIGIBLE_FIELDS:
        raise HTTPException(status_code=400, detail="This credential field does not support object storage mode")

    deleted_object_uri, _ = _clear_object_asset_binding(config, field_name=field_name)
    if deleted_object_uri is None:
        raise HTTPException(status_code=404, detail="No object asset bound for this credential field")

    deleted_file = False
    if delete_file:
        deleted_file = delete_object_asset(deleted_object_uri)

    db.commit()
    return PaymentCredentialDeleteResponse(
        config_id=config.id,
        updated_field=field_name,
        deleted_object_uri=deleted_object_uri,
        deleted_file=deleted_file,
        detail="Credential asset unbound from payment config and file deleted" if deleted_file else "Credential asset unbound from payment config",
    )


@router.get("/binding/active", response_model=list[PaymentConfigResponse], summary="List currently active bound payment configs")
def active_payment_bindings(
    _: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[PaymentConfigResponse]:
    configs = db.scalars(select(PaymentProviderConfig).where(PaymentProviderConfig.is_active.is_(True))).all()
    return [_serialize_config(config) for config in configs]
