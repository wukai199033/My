from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from app.models.entities import PaymentChannel


class PaymentConfigCreate(BaseModel):
    channel: PaymentChannel
    merchant_name: str = Field(min_length=1, max_length=255)
    merchant_id: str = Field(min_length=1, max_length=128)
    app_id: str | None = Field(default=None, max_length=128)
    api_key: str | None = None
    private_key: str | None = None
    public_key: str | None = None
    callback_url: HttpUrl | None = None
    is_sandbox: bool = True
    is_active: bool = False
    extra_config: dict[str, Any] | None = Field(
        default=None,
        description="Provider-specific options. Suggested keys: gateway_base_url, private_key_path, public_key_path, merchant_serial_no, platform_serial_no, api_v3_key, sign_type, callback_tolerance_seconds, callback_replay_ttl_seconds.",
    )


class PaymentConfigUpdate(BaseModel):
    merchant_name: str | None = Field(default=None, min_length=1, max_length=255)
    merchant_id: str | None = Field(default=None, min_length=1, max_length=128)
    app_id: str | None = Field(default=None, max_length=128)
    api_key: str | None = None
    private_key: str | None = None
    public_key: str | None = None
    callback_url: HttpUrl | None = None
    is_sandbox: bool | None = None
    is_active: bool | None = None
    extra_config: dict[str, Any] | None = Field(
        default=None,
        description="Provider-specific options. Suggested keys: gateway_base_url, private_key_path, public_key_path, merchant_serial_no, platform_serial_no, api_v3_key, sign_type, callback_tolerance_seconds, callback_replay_ttl_seconds.",
    )


class PaymentConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    channel: PaymentChannel
    merchant_name: str
    merchant_id: str
    app_id: str | None = None
    callback_url: str | None = None
    is_sandbox: bool
    is_active: bool
    extra_config: dict[str, Any] | None = None


class ActivatePaymentConfigRequest(BaseModel):
    is_active: bool = True


class PaymentCredentialUploadResponse(BaseModel):
    config_id: int
    updated_field: str
    storage_mode: str
    file_name: str | None = None
    object_key: str | None = None
    object_uri: str | None = None
    detail: str


class PaymentCredentialUploadReservationRequest(BaseModel):
    field_name: str = Field(
        description="private_key | public_key | wechat_private_key_path | wechat_platform_public_key_path | alipay_private_key_path | alipay_public_key_path"
    )
    file_name: str = Field(min_length=1, max_length=255)


class PaymentCredentialUploadReservationResponse(BaseModel):
    config_id: int
    field_name: str
    file_name: str
    object_key: str
    object_uri: str
    upload_token: str
    upload_method: str
    upload_url: str
    expires_in_seconds: int
    detail: str


class PaymentCredentialBindUploadRequest(BaseModel):
    field_name: str = Field(
        description="private_key | public_key | wechat_private_key_path | wechat_platform_public_key_path | alipay_private_key_path | alipay_public_key_path"
    )
    upload_token: str = Field(min_length=1)


class PaymentCredentialBindUploadResponse(BaseModel):
    config_id: int
    updated_field: str
    storage_mode: str
    object_key: str
    object_uri: str
    detail: str


class PaymentCredentialAssetVersion(BaseModel):
    version: int
    object_key: str
    object_uri: str
    file_name: str | None = None
    is_active: bool


class PaymentCredentialAssetEntry(BaseModel):
    field_name: str
    current_object_key: str | None = None
    current_object_uri: str | None = None
    file_name: str | None = None
    versions: list[PaymentCredentialAssetVersion] = Field(default_factory=list)


class PaymentCredentialAssetListResponse(BaseModel):
    config_id: int
    assets: list[PaymentCredentialAssetEntry]


class PaymentCredentialDeleteResponse(BaseModel):
    config_id: int
    updated_field: str
    deleted_object_uri: str | None = None
    deleted_file: bool
    detail: str
