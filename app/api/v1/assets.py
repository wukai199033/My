from __future__ import annotations

from collections import defaultdict
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_permission
from app.core.cache import get_json
from app.core.config import settings
from app.models.entities import Page, PageTemplate, PaymentProviderConfig, Product, User
from app.schemas.asset import (
    AssetAuditDeliveryHistoryResponse,
    AssetAuditDeliveryRecord,
    AssetAuditDigestResponse,
    AssetAuditResponse,
    AssetAuditGroupedResponse,
    AssetAuditHistoryResponse,
    AssetDeletePrecheckResponse,
    AssetDeleteResponse,
    AssetItem,
    AssetListResponse,
    AssetReferenceExportResponse,
    AssetReferenceExportRow,
    AssetReference,
    AssetStatsBucket,
    AssetStatsResponse,
    AssetType,
)
from app.services.asset_audit import (
    ASSET_AUDIT_CACHE_KEY,
    ASSET_AUDIT_HISTORY_CACHE_KEY,
    build_asset_audit,
    filter_asset_audit,
    group_asset_audit,
)
from app.services.asset_digest import build_asset_audit_digest
from app.services.notifications import get_latest_asset_audit_delivery_record, list_asset_audit_delivery_records
from app.services.object_storage import build_public_url, delete_object, list_objects
from app.services.payment_crypto import OBJECT_URI_PREFIX, build_object_uri

router = APIRouter(prefix="/assets", tags=["assets"])


def _normalize_object_key(value: str | None) -> str | None:
    if not value:
        return None
    if value.startswith(OBJECT_URI_PREFIX):
        return value[len(OBJECT_URI_PREFIX) :]
    parsed = urlsplit(value)
    if parsed.scheme and parsed.netloc:
        path = parsed.path.lstrip("/")
        bucket_prefix = f"{settings.minio_bucket}/"
        if path.startswith(bucket_prefix):
            return path[len(bucket_prefix) :]
        return path or None
    return value.lstrip("/") or None


def _load_owner_map(db: Session) -> dict[int, str]:
    return {user.id: user.username for user in db.scalars(select(User)).all()}


def _build_product_asset_items(db: Session) -> list[AssetItem]:
    referenced_by_key: dict[str, list[AssetReference]] = defaultdict(list)
    for product in db.scalars(select(Product)).all():
        candidates = []
        if product.cover_image:
            candidates.append(("cover_image", product.cover_image))
        for image in product.images or []:
            candidates.append(("images", image))
        for field_name, raw_value in candidates:
            object_key = _normalize_object_key(raw_value)
            if not object_key:
                continue
            referenced_by_key[object_key].append(
                AssetReference(
                    resource_type="product",
                    resource_id=product.id,
                    resource_label=product.name,
                    field_name=field_name,
                    is_active=True,
                )
            )

    storage_objects = {item.object_key: item for item in list_objects("products/")}
    all_keys = sorted(set(storage_objects) | set(referenced_by_key))
    items: list[AssetItem] = []
    for object_key in all_keys:
        references = referenced_by_key.get(object_key, [])
        items.append(
            AssetItem(
                asset_type="product_image",
                object_key=object_key,
                public_url=build_public_url(object_key),
                exists_in_storage=object_key in storage_objects,
                reference_count=len(references),
                is_referenced=bool(references),
                references=references,
                metadata={
                    "prefix": "products",
                    "business_module": "product_catalog",
                    "owners": ["unassigned"],
                    "size": storage_objects.get(object_key).size if object_key in storage_objects else 0,
                    "last_modified_ts": storage_objects.get(object_key).last_modified_ts if object_key in storage_objects else None,
                },
            )
        )
    return items


def _build_payment_asset_items(db: Session) -> list[AssetItem]:
    referenced_by_key: dict[str, list[AssetReference]] = defaultdict(list)
    metadata_by_key: dict[str, dict] = defaultdict(dict)
    owner_map = _load_owner_map(db)
    for config in db.scalars(select(PaymentProviderConfig)).all():
        extra_config = dict(config.extra_config or {})
        versions_by_field = dict(extra_config.get("asset_versions") or {})
        for field_name, versions in versions_by_field.items():
            for version in versions:
                object_key = version.get("object_key")
                if not object_key:
                    continue
                referenced_by_key[object_key].append(
                    AssetReference(
                        resource_type="payment_config",
                        resource_id=config.id,
                        resource_label=f"{config.channel.value}:{config.merchant_id}",
                        field_name=field_name,
                        is_active=bool(version.get("is_active")),
                    )
                )
                metadata_by_key[object_key] = {
                    "field_name": field_name,
                    "channel": config.channel.value,
                    "merchant_id": config.merchant_id,
                    "file_name": version.get("file_name"),
                    "version": version.get("version"),
                    "business_module": "payment_config",
                    "owners": [owner_map.get(config.created_by, "unassigned")],
                }

    storage_objects = {item.object_key: item for item in list_objects("payments/")}
    all_keys = sorted(set(storage_objects) | set(referenced_by_key))
    items: list[AssetItem] = []
    for object_key in all_keys:
        references = referenced_by_key.get(object_key, [])
        metadata = dict(metadata_by_key.get(object_key, {"prefix": "payments", "business_module": "payment_config", "owners": ["unassigned"]}))
        metadata["size"] = storage_objects.get(object_key).size if object_key in storage_objects else 0
        metadata["last_modified_ts"] = storage_objects.get(object_key).last_modified_ts if object_key in storage_objects else None
        items.append(
            AssetItem(
                asset_type="payment_credential",
                object_key=object_key,
                object_uri=build_object_uri(object_key),
                public_url=build_public_url(object_key),
                exists_in_storage=object_key in storage_objects,
                reference_count=len(references),
                is_referenced=bool(references),
                references=references,
                metadata=metadata,
            )
        )
    return items


def _iter_schema_media(schema: dict | None) -> list[str]:
    if not isinstance(schema, dict):
        return []

    object_keys: list[str] = []

    def walk(node: dict) -> None:
        props = node.get("props", {}) if isinstance(node, dict) else {}
        if isinstance(props, dict):
            src = _normalize_object_key(props.get("src"))
            if src:
                object_keys.append(src)
            slides = props.get("slides", [])
            if isinstance(slides, list):
                for slide in slides:
                    if not isinstance(slide, dict):
                        continue
                    slide_src = _normalize_object_key(slide.get("src") or slide.get("image") or slide.get("imageUrl"))
                    if slide_src:
                        object_keys.append(slide_src)
        children = node.get("children", []) if isinstance(node, dict) else []
        if isinstance(children, list):
            for child in children:
                if isinstance(child, dict):
                    walk(child)

    walk(schema)
    return object_keys


def _build_page_media_asset_items(db: Session) -> list[AssetItem]:
    referenced_by_key: dict[str, list[AssetReference]] = defaultdict(list)
    owner_map = _load_owner_map(db)
    owners_by_key: dict[str, set[str]] = defaultdict(set)
    for page in db.scalars(select(Page)).all():
        page_refs = [
            ("page_schema", _iter_schema_media(page.page_schema)),
            ("published_schema", _iter_schema_media(page.published_schema)),
        ]
        for field_name, object_keys in page_refs:
            for object_key in object_keys:
                owners_by_key[object_key].add(owner_map.get(page.created_by, "unassigned"))
                referenced_by_key[object_key].append(
                    AssetReference(
                        resource_type="page",
                        resource_id=page.id,
                        resource_label=page.name,
                        field_name=field_name,
                        is_active=page.status == "published" if field_name == "published_schema" else True,
                    )
                )

    for template in db.scalars(select(PageTemplate)).all():
        preview_key = _normalize_object_key(template.preview_image)
        if preview_key:
            owners_by_key[preview_key].add(owner_map.get(template.created_by, "unassigned"))
            referenced_by_key[preview_key].append(
                AssetReference(
                    resource_type="template",
                    resource_id=template.id,
                    resource_label=template.name,
                    field_name="preview_image",
                    is_active=True,
                )
            )
        for object_key in _iter_schema_media(template.template_schema):
            owners_by_key[object_key].add(owner_map.get(template.created_by, "unassigned"))
            referenced_by_key[object_key].append(
                AssetReference(
                    resource_type="template",
                    resource_id=template.id,
                    resource_label=template.name,
                    field_name="template_schema",
                    is_active=True,
                )
            )

    storage_objects = {item.object_key: item for item in list_objects("pages/")}
    all_keys = sorted(set(storage_objects) | set(referenced_by_key))
    items: list[AssetItem] = []
    for object_key in all_keys:
        references = referenced_by_key.get(object_key, [])
        items.append(
            AssetItem(
                asset_type="page_media",
                object_key=object_key,
                public_url=build_public_url(object_key),
                exists_in_storage=object_key in storage_objects,
                reference_count=len(references),
                is_referenced=bool(references),
                references=references,
                metadata={
                    "prefix": "pages",
                    "business_module": "page_builder",
                    "owners": sorted(owners_by_key.get(object_key) or {"unassigned"}),
                    "size": storage_objects.get(object_key).size if object_key in storage_objects else 0,
                    "last_modified_ts": storage_objects.get(object_key).last_modified_ts if object_key in storage_objects else None,
                },
            )
        )
    return items


def _build_items_by_type(asset_type: AssetType, db: Session) -> list[AssetItem]:
    if asset_type == "product_image":
        return _build_product_asset_items(db)
    if asset_type == "payment_credential":
        return _build_payment_asset_items(db)
    return _build_page_media_asset_items(db)


def _matches_keyword(item: AssetItem, keyword: str) -> bool:
    normalized = keyword.lower().strip()
    if not normalized:
        return True
    haystacks = [
        item.asset_type,
        item.object_key,
        item.object_uri or "",
        item.public_url,
        *(str(value) for value in item.metadata.values() if value is not None),
        *(reference.resource_type for reference in item.references if reference.resource_type),
        *(reference.resource_label for reference in item.references if reference.resource_label),
        *(reference.field_name for reference in item.references if reference.field_name),
    ]
    return any(normalized in str(value).lower() for value in haystacks)


def _sort_items(items: list[AssetItem], sort_by: str, sort_order: str) -> list[AssetItem]:
    reverse = sort_order == "desc"

    def sort_value(item: AssetItem):
        if sort_by == "reference_count":
            return item.reference_count
        if sort_by == "size":
            return int(item.metadata.get("size") or 0)
        if sort_by == "last_modified_ts":
            return float(item.metadata.get("last_modified_ts") or 0)
        if sort_by == "asset_type":
            return item.asset_type
        return item.object_key

    return sorted(items, key=sort_value, reverse=reverse)


def _collect_assets(
    db: Session,
    *,
    asset_type: AssetType | None = None,
    referenced: bool | None = None,
    keyword: str | None = None,
    sort_by: str = "object_key",
    sort_order: str = "asc",
) -> list[AssetItem]:
    items: list[AssetItem] = []
    if asset_type in {None, "product_image"}:
        items.extend(_build_product_asset_items(db))
    if asset_type in {None, "payment_credential"}:
        items.extend(_build_payment_asset_items(db))
    if asset_type in {None, "page_media"}:
        items.extend(_build_page_media_asset_items(db))
    if referenced is not None:
        items = [item for item in items if item.is_referenced is referenced]
    if keyword:
        items = [item for item in items if _matches_keyword(item, keyword)]
    return _sort_items(items, sort_by, sort_order)


def collect_assets_for_audit(
    db: Session,
    *,
    asset_type: AssetType | None = None,
    keyword: str | None = None,
    sort_by: str = "object_key",
    sort_order: str = "asc",
) -> list[AssetItem]:
    return _collect_assets(
        db,
        asset_type=asset_type,
        referenced=None,
        keyword=keyword,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("", response_model=AssetListResponse, summary="List managed assets and reference status")
def list_assets(
    asset_type: AssetType | None = Query(default=None),
    referenced: bool | None = Query(default=None),
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="object_key", pattern="^(object_key|asset_type|reference_count|size|last_modified_ts)$"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    _: User = Depends(require_permission("asset:read")),
    db: Session = Depends(get_db),
) -> AssetListResponse:
    items = _collect_assets(
        db,
        asset_type=asset_type,
        referenced=referenced,
        keyword=keyword,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    total = len(items)
    start = (page - 1) * page_size
    paginated_items = items[start : start + page_size]
    return AssetListResponse(items=paginated_items, total=total, page=page, page_size=page_size)


@router.get(
    "/export/references",
    response_model=AssetReferenceExportResponse,
    summary="Export flattened asset reference details for operations",
)
def export_asset_references(
    asset_type: AssetType | None = Query(default=None),
    referenced: bool | None = Query(default=None),
    keyword: str | None = Query(default=None),
    sort_by: str = Query(default="object_key", pattern="^(object_key|asset_type|reference_count|size|last_modified_ts)$"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    include_unreferenced: bool = Query(default=True),
    _: User = Depends(require_permission("asset:read")),
    db: Session = Depends(get_db),
) -> AssetReferenceExportResponse:
    items = _collect_assets(
        db,
        asset_type=asset_type,
        referenced=referenced,
        keyword=keyword,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    rows: list[AssetReferenceExportRow] = []
    for item in items:
        if item.references:
            for reference in item.references:
                rows.append(
                    AssetReferenceExportRow(
                        asset_type=item.asset_type,
                        object_key=item.object_key,
                        object_uri=item.object_uri,
                        public_url=item.public_url,
                        exists_in_storage=item.exists_in_storage,
                        reference_count=item.reference_count,
                        resource_type=reference.resource_type,
                        resource_id=reference.resource_id,
                        resource_label=reference.resource_label,
                        field_name=reference.field_name,
                        is_active=reference.is_active,
                        metadata=item.metadata,
                    )
                )
        elif include_unreferenced:
            rows.append(
                AssetReferenceExportRow(
                    asset_type=item.asset_type,
                    object_key=item.object_key,
                    object_uri=item.object_uri,
                    public_url=item.public_url,
                    exists_in_storage=item.exists_in_storage,
                    reference_count=item.reference_count,
                    metadata=item.metadata,
                )
            )
    return AssetReferenceExportResponse(rows=rows, total=len(rows))


@router.get(
    "/stats",
    response_model=AssetStatsResponse,
    summary="Summarize asset counts and storage usage by business prefix",
)
def asset_stats(
    _: User = Depends(require_permission("asset:read")),
    db: Session = Depends(get_db),
) -> AssetStatsResponse:
    buckets: list[AssetStatsBucket] = []
    for current_type in ("product_image", "payment_credential", "page_media"):
        items = _build_items_by_type(current_type, db)
        buckets.append(
            AssetStatsBucket(
                asset_type=current_type,
                total_objects=len(items),
                referenced_objects=sum(1 for item in items if item.is_referenced),
                unreferenced_objects=sum(1 for item in items if not item.is_referenced),
                missing_objects=sum(1 for item in items if not item.exists_in_storage),
                total_bytes=sum(int(item.metadata.get("size") or 0) for item in items if item.exists_in_storage),
            )
        )
    return AssetStatsResponse(
        buckets=buckets,
        total_objects=sum(item.total_objects for item in buckets),
        total_bytes=sum(item.total_bytes for item in buckets),
    )


@router.get(
    "/audit",
    response_model=AssetAuditResponse,
    summary="Run an asset health audit across storage and business references",
)
def audit_assets(
    asset_type: AssetType | None = Query(default=None),
    keyword: str | None = Query(default=None),
    hot_threshold: int = Query(default_factory=lambda: settings.asset_audit_default_hot_threshold, ge=1),
    severity: str | None = Query(default=None, pattern="^(critical|warning|info)$"),
    _: User = Depends(require_permission("asset:read")),
    db: Session = Depends(get_db),
) -> AssetAuditResponse:
    items = collect_assets_for_audit(db, asset_type=asset_type, keyword=keyword)
    audit = build_asset_audit(items, hot_threshold=hot_threshold, asset_type=asset_type)
    return filter_asset_audit(audit, severity=severity)


@router.get(
    "/audit/report-preview",
    response_model=AssetAuditDigestResponse,
    summary="Preview an asset audit digest and daily report content",
)
def preview_asset_audit_report(
    asset_type: AssetType | None = Query(default=None),
    keyword: str | None = Query(default=None),
    hot_threshold: int = Query(default_factory=lambda: settings.asset_audit_default_hot_threshold, ge=1),
    severity: str | None = Query(default_factory=lambda: settings.asset_audit_notify_severity, pattern="^(critical|warning|info)$"),
    _: User = Depends(require_permission("asset:read")),
    db: Session = Depends(get_db),
) -> AssetAuditDigestResponse:
    items = collect_assets_for_audit(db, asset_type=asset_type, keyword=keyword)
    audit = build_asset_audit(items, hot_threshold=hot_threshold, asset_type=asset_type)
    filtered = filter_asset_audit(audit, severity=severity)
    return build_asset_audit_digest(filtered, severity=severity)


@router.get(
    "/audit/latest/report-preview",
    response_model=AssetAuditDigestResponse,
    summary="Preview notification content from the latest cached asset audit",
)
def preview_latest_asset_audit_report(
    severity: str | None = Query(default_factory=lambda: settings.asset_audit_notify_severity, pattern="^(critical|warning|info)$"),
    _: User = Depends(require_permission("asset:read")),
) -> AssetAuditDigestResponse:
    payload = get_json(ASSET_AUDIT_CACHE_KEY)
    if payload is None:
        raise HTTPException(status_code=404, detail="No cached asset audit result found")
    audit = AssetAuditResponse.model_validate(payload)
    filtered = filter_asset_audit(audit, severity=severity)
    return build_asset_audit_digest(filtered, severity=severity)


@router.get(
    "/audit/latest",
    response_model=AssetAuditResponse,
    summary="Get the latest cached asset health audit result",
)
def latest_asset_audit(_: User = Depends(require_permission("asset:read"))) -> AssetAuditResponse:
    payload = get_json(ASSET_AUDIT_CACHE_KEY)
    if payload is None:
        raise HTTPException(status_code=404, detail="No cached asset audit result found")
    return AssetAuditResponse.model_validate(payload)


@router.get(
    "/audit/delivery/latest",
    response_model=AssetAuditDeliveryRecord,
    summary="Get the latest asset audit notification delivery record",
)
def latest_asset_audit_delivery(_: User = Depends(require_permission("asset:read"))) -> AssetAuditDeliveryRecord:
    record = get_latest_asset_audit_delivery_record()
    if record is None:
        raise HTTPException(status_code=404, detail="No asset audit delivery record found")
    return record


@router.get(
    "/audit/delivery/history",
    response_model=AssetAuditDeliveryHistoryResponse,
    summary="Get recent asset audit notification delivery records",
)
def asset_audit_delivery_history(
    limit: int = Query(default=10, ge=1, le=50),
    _: User = Depends(require_permission("asset:read")),
) -> AssetAuditDeliveryHistoryResponse:
    items = list_asset_audit_delivery_records(limit=limit)
    return AssetAuditDeliveryHistoryResponse(items=items, total=len(items))


@router.get(
    "/audit/history",
    response_model=AssetAuditHistoryResponse,
    summary="Get recent cached asset audit history",
)
def asset_audit_history(
    limit: int = Query(default=10, ge=1, le=50),
    severity: str | None = Query(default=None, pattern="^(critical|warning|info)$"),
    _: User = Depends(require_permission("asset:read")),
) -> AssetAuditHistoryResponse:
    payload = get_json(ASSET_AUDIT_HISTORY_CACHE_KEY) or {"entries": []}
    entries = [AssetAuditResponse.model_validate(item) for item in payload.get("entries", [])[:limit]]
    if severity is not None:
        entries = [filter_asset_audit(entry, severity=severity) for entry in entries]
    return AssetAuditHistoryResponse(entries=entries, total=len(entries))


@router.get(
    "/audit/groups",
    response_model=AssetAuditGroupedResponse,
    summary="Group current asset audit issues by business module or owner",
)
def group_asset_audit_issues(
    group_by: str = Query(default="business_module", pattern="^(business_module|owner)$"),
    asset_type: AssetType | None = Query(default=None),
    keyword: str | None = Query(default=None),
    hot_threshold: int = Query(default_factory=lambda: settings.asset_audit_default_hot_threshold, ge=1),
    severity: str | None = Query(default=None, pattern="^(critical|warning|info)$"),
    _: User = Depends(require_permission("asset:read")),
    db: Session = Depends(get_db),
) -> AssetAuditGroupedResponse:
    items = collect_assets_for_audit(db, asset_type=asset_type, keyword=keyword)
    audit = build_asset_audit(items, hot_threshold=hot_threshold, asset_type=asset_type)
    return group_asset_audit(audit, group_by=group_by, severity=severity)


@router.get(
    "/{asset_type}/{object_key:path}/precheck-delete",
    response_model=AssetDeletePrecheckResponse,
    summary="Check whether an asset can be safely deleted",
)
def precheck_delete_asset(
    asset_type: AssetType,
    object_key: str,
    _: User = Depends(require_permission("asset:read")),
    db: Session = Depends(get_db),
) -> AssetDeletePrecheckResponse:
    normalized_key = object_key.lstrip("/")
    matched = next((item for item in _build_items_by_type(asset_type, db) if item.object_key == normalized_key), None)
    if matched is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    can_delete = matched.exists_in_storage and not matched.is_referenced
    if matched.is_referenced:
        detail = "Asset is still referenced and cannot be deleted yet"
    elif matched.exists_in_storage:
        detail = "Asset can be deleted safely"
    else:
        detail = "Asset has no storage object to delete"
    return AssetDeletePrecheckResponse(
        asset_type=asset_type,
        object_key=normalized_key,
        exists_in_storage=matched.exists_in_storage,
        is_referenced=matched.is_referenced,
        can_delete=can_delete,
        reference_count=matched.reference_count,
        references=matched.references,
        detail=detail,
    )


@router.delete(
    "/{asset_type}/{object_key:path}",
    response_model=AssetDeleteResponse,
    summary="Delete an unreferenced asset object from storage",
)
def delete_asset(
    asset_type: AssetType,
    object_key: str,
    _: User = Depends(require_permission("asset:delete")),
    db: Session = Depends(get_db),
) -> AssetDeleteResponse:
    normalized_key = object_key.lstrip("/")
    precheck = precheck_delete_asset(asset_type, normalized_key, _, db)
    if precheck.is_referenced:
        raise HTTPException(status_code=409, detail=precheck.detail)
    if not precheck.exists_in_storage:
        raise HTTPException(status_code=404, detail="Asset object does not exist in storage")
    deleted = delete_object(normalized_key)
    if not deleted:
        raise HTTPException(status_code=404, detail="Asset object does not exist in storage")
    return AssetDeleteResponse(
        asset_type=asset_type,
        object_key=normalized_key,
        deleted=True,
        detail="Asset object deleted from storage",
    )
