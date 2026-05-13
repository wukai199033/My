from __future__ import annotations

from datetime import datetime, timezone

from app.api.v1.assets import collect_assets_for_audit
from app.core.cache import get_json, set_json
from app.core.config import settings
from app.db.session import SessionLocal
from app.api.v1.payment_configs import UPLOAD_RESERVATION_TTL_SECONDS
from app.schemas.asset import AssetAuditDigestResponse, AssetAuditResponse
from app.services.asset_audit import (
    ASSET_AUDIT_CACHE_KEY,
    ASSET_AUDIT_HISTORY_CACHE_KEY,
    ASSET_AUDIT_HISTORY_LIMIT,
    build_asset_audit,
    filter_asset_audit,
)
from app.services.asset_digest import build_asset_audit_digest
from app.services.notifications import send_asset_audit_digest_webhook
from app.services.object_storage import delete_object, list_objects
from app.tasks.celery_app import celery_app

PENDING_PAYMENT_UPLOAD_PREFIX = "_pending/payment-configs/"


@celery_app.task(name="assets.cleanup_stale_pending_payment_uploads")
def cleanup_stale_pending_payment_uploads(max_age_seconds: int = UPLOAD_RESERVATION_TTL_SECONDS) -> int:
    now_ts = datetime.now(timezone.utc).timestamp()
    deleted = 0
    for item in list_objects(PENDING_PAYMENT_UPLOAD_PREFIX):
        if now_ts - item.last_modified_ts < max_age_seconds:
            continue
        if delete_object(item.object_key):
            deleted += 1
    return deleted


@celery_app.task(name="assets.run_health_audit")
def run_asset_health_audit(hot_threshold: int = 3) -> dict:
    db = SessionLocal()
    try:
        items = collect_assets_for_audit(db)
        result = build_asset_audit(items, hot_threshold=hot_threshold)
        payload = result.model_dump(mode="json")
        set_json(ASSET_AUDIT_CACHE_KEY, payload, ttl_seconds=86400)
        history_payload = get_json(ASSET_AUDIT_HISTORY_CACHE_KEY) or {"entries": []}
        history_entries = [payload, *history_payload.get("entries", [])][:ASSET_AUDIT_HISTORY_LIMIT]
        set_json(ASSET_AUDIT_HISTORY_CACHE_KEY, {"entries": history_entries}, ttl_seconds=86400 * 7)
        return payload
    finally:
        db.close()


@celery_app.task(name="assets.generate_audit_digest")
def generate_asset_audit_digest(hot_threshold: int | None = None, severity: str | None = None) -> dict:
    selected_hot_threshold = hot_threshold or settings.asset_audit_default_hot_threshold
    payload = run_asset_health_audit(hot_threshold=selected_hot_threshold)
    audit_model = AssetAuditResponse.model_validate(payload)
    selected_severity = severity or settings.asset_audit_notify_severity
    filtered_audit = filter_asset_audit(audit_model, severity=selected_severity)
    digest = build_asset_audit_digest(filtered_audit, severity=selected_severity)
    return digest.model_dump(mode="json")


@celery_app.task(name="assets.send_audit_digest_notification")
def send_asset_audit_digest_notification(hot_threshold: int | None = None, severity: str | None = None) -> dict:
    digest_payload = generate_asset_audit_digest(hot_threshold=hot_threshold, severity=severity)
    digest_model = AssetAuditDigestResponse.model_validate(digest_payload)
    delivery = send_asset_audit_digest_webhook(digest_model)
    return {
        "digest": digest_payload,
        "delivery": delivery,
    }
