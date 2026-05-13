from __future__ import annotations

from datetime import datetime, timezone
import json
import time
from typing import Any
from uuid import uuid4

import httpx

from app.core.config import settings
from app.schemas.asset import AssetAuditDeliveryAttempt, AssetAuditDeliveryRecord, AssetAuditDigestResponse
from app.services.object_storage import get_text_object, list_objects, put_text_object


def build_asset_audit_webhook_payload(digest: AssetAuditDigestResponse) -> dict[str, Any]:
    return {
        "event": "asset_audit_digest",
        "title": digest.title,
        "severity": digest.severity,
        "generated_at": digest.generated_at,
        "hot_threshold": digest.hot_threshold,
        "recipients": digest.recipients,
        "summary_text": digest.summary_text,
        "report_markdown": digest.report_markdown,
    }


def _build_delivery_record_object_key(sent_at: datetime, delivered: bool) -> str:
    status = "success" if delivered else "failed"
    return (
        f"{settings.asset_audit_delivery_log_prefix.rstrip('/')}/"
        f"{sent_at.strftime('%Y/%m/%d')}/{status}-{sent_at.strftime('%H%M%S')}-{uuid4().hex[:8]}.json"
    )


def _persist_delivery_record(record: AssetAuditDeliveryRecord) -> None:
    put_text_object(record.record_object_key, record.model_dump_json(indent=2))


def _build_delivery_record(
    digest: AssetAuditDigestResponse,
    *,
    delivered: bool,
    target: str | None,
    status_code: int | None,
    detail: str,
    attempt_count: int,
    max_attempts: int,
    attempts: list[AssetAuditDeliveryAttempt],
) -> AssetAuditDeliveryRecord:
    sent_at = datetime.now(timezone.utc)
    return AssetAuditDeliveryRecord(
        sent_at=sent_at.isoformat(),
        channel="webhook",
        delivered=delivered,
        target=target,
        status_code=status_code,
        detail=detail,
        record_object_key=_build_delivery_record_object_key(sent_at, delivered),
        attempt_count=attempt_count,
        max_attempts=max_attempts,
        digest_generated_at=digest.generated_at,
        digest_title=digest.title,
        severity=digest.severity,
        recipients=digest.recipients,
        summary_text=digest.summary_text,
        attempts=attempts,
    )


def send_asset_audit_digest_webhook(digest: AssetAuditDigestResponse) -> dict[str, Any]:
    if not settings.asset_audit_webhook_enabled:
        return {"delivered": False, "channel": "webhook", "detail": "Asset audit webhook is disabled"}
    if not settings.asset_audit_webhook_url:
        raise ValueError("ASSET_AUDIT_WEBHOOK_URL is required when webhook delivery is enabled")

    headers = {"Content-Type": "application/json", "User-Agent": "youzan-lite-asset-audit/1.0"}
    if settings.asset_audit_webhook_auth_token:
        headers[settings.asset_audit_webhook_auth_header] = settings.asset_audit_webhook_auth_token

    payload = build_asset_audit_webhook_payload(digest)
    attempts: list[AssetAuditDeliveryAttempt] = []
    max_attempts = settings.asset_audit_webhook_max_retries + 1
    last_status_code: int | None = None
    last_detail = "Asset audit webhook delivery failed"

    for attempt in range(1, max_attempts + 1):
        try:
            with httpx.Client(timeout=settings.asset_audit_webhook_timeout_seconds) as client:
                response = client.post(settings.asset_audit_webhook_url, json=payload, headers=headers)
                response.raise_for_status()
            last_status_code = response.status_code
            attempts.append(
                AssetAuditDeliveryAttempt(
                    attempt=attempt,
                    delivered=True,
                    status_code=response.status_code,
                    detail="Asset audit digest delivered",
                )
            )
            record = _build_delivery_record(
                digest,
                delivered=True,
                target=settings.asset_audit_webhook_url,
                status_code=response.status_code,
                detail="Asset audit digest delivered",
                attempt_count=attempt,
                max_attempts=max_attempts,
                attempts=attempts,
            )
            _persist_delivery_record(record)
            return record.model_dump(mode="json")
        except Exception as exc:
            last_status_code = getattr(getattr(exc, "response", None), "status_code", None)
            last_detail = str(exc)
            attempts.append(
                AssetAuditDeliveryAttempt(
                    attempt=attempt,
                    delivered=False,
                    status_code=last_status_code,
                    detail=last_detail,
                )
            )
            if attempt < max_attempts:
                time.sleep(settings.asset_audit_webhook_backoff_seconds * (2 ** (attempt - 1)))

    record = _build_delivery_record(
        digest,
        delivered=False,
        target=settings.asset_audit_webhook_url,
        status_code=last_status_code,
        detail=last_detail,
        attempt_count=max_attempts,
        max_attempts=max_attempts,
        attempts=attempts,
    )
    _persist_delivery_record(record)
    return record.model_dump(mode="json")


def list_asset_audit_delivery_records(limit: int = 10) -> list[AssetAuditDeliveryRecord]:
    objects = sorted(
        list_objects(settings.asset_audit_delivery_log_prefix),
        key=lambda item: item.last_modified_ts,
        reverse=True,
    )
    records: list[AssetAuditDeliveryRecord] = []
    for item in objects[:limit]:
        records.append(AssetAuditDeliveryRecord.model_validate(json.loads(get_text_object(item.object_key))))
    return records


def get_latest_asset_audit_delivery_record() -> AssetAuditDeliveryRecord | None:
    records = list_asset_audit_delivery_records(limit=1)
    return records[0] if records else None
