from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


AssetType = Literal["product_image", "payment_credential", "page_media"]


class AssetReference(BaseModel):
    resource_type: str
    resource_id: int
    resource_label: str
    field_name: str | None = None
    is_active: bool | None = None


class AssetItem(BaseModel):
    asset_type: AssetType
    object_key: str
    object_uri: str | None = None
    public_url: str
    exists_in_storage: bool
    reference_count: int
    is_referenced: bool
    references: list[AssetReference] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AssetListResponse(BaseModel):
    items: list[AssetItem]
    total: int
    page: int = 1
    page_size: int = 20


class AssetDeleteResponse(BaseModel):
    asset_type: AssetType
    object_key: str
    deleted: bool
    detail: str


class AssetDeletePrecheckResponse(BaseModel):
    asset_type: AssetType
    object_key: str
    exists_in_storage: bool
    is_referenced: bool
    can_delete: bool
    reference_count: int
    references: list[AssetReference] = Field(default_factory=list)
    detail: str


class AssetStatsBucket(BaseModel):
    asset_type: AssetType
    total_objects: int
    referenced_objects: int
    unreferenced_objects: int
    missing_objects: int
    total_bytes: int


class AssetStatsResponse(BaseModel):
    buckets: list[AssetStatsBucket]
    total_objects: int
    total_bytes: int


class AssetReferenceExportRow(BaseModel):
    asset_type: AssetType
    object_key: str
    object_uri: str | None = None
    public_url: str
    exists_in_storage: bool
    reference_count: int
    resource_type: str | None = None
    resource_id: int | None = None
    resource_label: str | None = None
    field_name: str | None = None
    is_active: bool | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class AssetReferenceExportResponse(BaseModel):
    rows: list[AssetReferenceExportRow]
    total: int


class AssetAuditIssue(BaseModel):
    issue_type: Literal["orphan_in_storage", "missing_object", "hot_reference"]
    severity: Literal["warning", "critical", "info"]
    asset_type: AssetType
    object_key: str
    object_uri: str | None = None
    public_url: str
    reference_count: int
    detail: str
    references: list[AssetReference] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AssetAuditSummary(BaseModel):
    total_assets: int
    orphan_in_storage: int
    missing_object: int
    hot_reference: int


class AssetAuditResponse(BaseModel):
    generated_at: str
    hot_threshold: int
    asset_type: AssetType | None = None
    summary: AssetAuditSummary
    issues: list[AssetAuditIssue]


class AssetAuditHistoryResponse(BaseModel):
    entries: list[AssetAuditResponse]
    total: int


class AssetAuditGroupBucket(BaseModel):
    key: str
    issue_count: int
    orphan_in_storage: int
    missing_object: int
    hot_reference: int


class AssetAuditGroupedResponse(BaseModel):
    generated_at: str
    hot_threshold: int
    asset_type: AssetType | None = None
    group_by: Literal["business_module", "owner"]
    severity: Literal["critical", "warning", "info"] | None = None
    groups: list[AssetAuditGroupBucket]
    total_groups: int
    total_issues: int


class AssetAuditDigestResponse(BaseModel):
    generated_at: str
    hot_threshold: int
    severity: Literal["critical", "warning", "info"] | None = None
    recipients: list[str] = Field(default_factory=list)
    title: str
    summary_text: str
    report_markdown: str


class AssetAuditDeliveryAttempt(BaseModel):
    attempt: int
    delivered: bool
    status_code: int | None = None
    detail: str


class AssetAuditDeliveryRecord(BaseModel):
    sent_at: str
    channel: Literal["webhook"]
    delivered: bool
    target: str | None = None
    status_code: int | None = None
    detail: str
    record_object_key: str
    attempt_count: int
    max_attempts: int
    digest_generated_at: str
    digest_title: str
    severity: Literal["critical", "warning", "info"] | None = None
    recipients: list[str] = Field(default_factory=list)
    summary_text: str
    attempts: list[AssetAuditDeliveryAttempt] = Field(default_factory=list)


class AssetAuditDeliveryHistoryResponse(BaseModel):
    items: list[AssetAuditDeliveryRecord]
    total: int
