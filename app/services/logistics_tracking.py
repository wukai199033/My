from __future__ import annotations

import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import quote_plus
from uuid import uuid4

import httpx
from fastapi import HTTPException

from app.core.cache import delete_keys, get_json, remember_once, set_json
from app.core.config import settings


SIGNED_TRACKING_STATES = {"3", "SIGNED", "signed", "received"}
EXCEPTION_TRACKING_STATES = {"4", "EXCEPTION", "exception", "problem"}


@dataclass
class LogisticsTrackingResult:
    company_code: str
    tracking_no: str
    tracks: list[dict[str, str]]
    latest_status: str
    signed: bool
    exception: bool
    estimated_delivery_text: str | None
    raw: dict[str, Any]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _build_mock_tracks(tracking_no: str, company_code: str) -> LogisticsTrackingResult:
    normalized = tracking_no.upper()
    signed = normalized.endswith("OK") or normalized.endswith("3")
    now = _utcnow()
    tracks = [
        {
            "time": (now - timedelta(days=2)).isoformat(),
            "status": "picked_up",
            "content": f"{company_code} 已揽件",
            "location": "浙江省杭州市余杭区",
            "node_name": "仓前网点",
        },
        {
            "time": (now - timedelta(days=1)).isoformat(),
            "status": "in_transit",
            "content": "包裹运输中",
            "location": "浙江省杭州市余杭区",
            "node_name": "余杭转运中心",
        },
        {
            "time": now.isoformat(),
            "status": "signed" if signed else "in_transit",
            "content": "仓库已签收" if signed else "包裹已到达分拨中心",
            "location": "浙江省杭州市西湖区",
            "node_name": "西湖配送站",
        },
    ]
    latest_status = tracks[-1]["status"]
    return LogisticsTrackingResult(
        company_code=company_code,
        tracking_no=tracking_no,
        tracks=tracks,
        latest_status=latest_status,
        signed=latest_status == "signed",
        exception=False,
        estimated_delivery_text="预计明天 14:00-18:00送达" if not signed else None,
        raw={"provider": "mock", "tracks": tracks},
    )


def _md5_base64(value: str) -> str:
    digest = hashlib.md5(value.encode("utf-8")).hexdigest().encode("utf-8")
    return base64.b64encode(digest).decode("utf-8")


def _normalize_track_status(value: Any, content: str) -> str:
    raw_status = str(value or "").strip()
    lowered = raw_status.lower()
    content_lowered = content.lower()
    if raw_status in SIGNED_TRACKING_STATES or "签收" in content or "signed" in content_lowered:
        return "signed"
    if raw_status in EXCEPTION_TRACKING_STATES or "异常" in content or "退回" in content or "failed" in content_lowered:
        return "exception"
    if lowered in {"0", "1", "2", "picked_up", "pickup", "in_transit", "transit", "delivering"}:
        return "in_transit"
    return "in_transit"


def _normalize_tracks(raw_tracks: list[dict[str, Any]] | None) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    for item in raw_tracks or []:
        if not isinstance(item, dict):
            continue
        time_value = (
            item.get("AcceptTime")
            or item.get("time")
            or item.get("accept_time")
            or item.get("scan_time")
            or item.get("ftime")
            or _utcnow().isoformat()
        )
        content = str(
            item.get("AcceptStation")
            or item.get("content")
            or item.get("status_desc")
            or item.get("Remark")
            or item.get("description")
            or "物流状态已更新"
        ).strip()
        status = _normalize_track_status(item.get("Action") or item.get("status") or item.get("State"), content)
        location = str(
            item.get("location")
            or item.get("area")
            or item.get("city")
            or item.get("district")
            or item.get("AcceptAddress")
            or ""
        ).strip()
        node_name = str(item.get("station") or item.get("node_name") or item.get("site_name") or item.get("facility_name") or "").strip()
        normalized.append(
            {
                "time": str(time_value),
                "status": status,
                "content": content,
                "location": location,
                "node_name": node_name,
            }
        )
    normalized.sort(key=lambda item: item["time"])
    return normalized


def _resolve_estimated_delivery_text(raw_payload: dict[str, Any], tracks: list[dict[str, str]], *, signed: bool) -> str | None:
    if signed:
        return None
    for key in ("estimated_delivery_text", "estimated_delivery", "predict_time", "eta_text", "delivery_time_text"):
        value = raw_payload.get(key)
        if value:
            return str(value)
    eta = raw_payload.get("estimated_delivery_at") or raw_payload.get("predict_delivery_time") or raw_payload.get("eta")
    if eta:
        return f"预计 {eta}送达"
    if tracks:
        return "预计明天 14:00-18:00送达"
    return None


def _normalize_result(*, company_code: str, tracking_no: str, raw_payload: dict[str, Any]) -> LogisticsTrackingResult:
    data_payload = raw_payload.get("data")
    raw_tracks = raw_payload.get("Traces") or raw_payload.get("traces")
    if raw_tracks is None and isinstance(data_payload, dict):
        raw_tracks = data_payload.get("traces")
    elif raw_tracks is None:
        raw_tracks = data_payload
    tracks = _normalize_tracks(raw_tracks)
    latest_status = tracks[-1]["status"] if tracks else _normalize_track_status(raw_payload.get("State") or raw_payload.get("state"), "")
    signed = latest_status == "signed" or str(raw_payload.get("State") or raw_payload.get("state") or "") in SIGNED_TRACKING_STATES
    exception = latest_status == "exception" or str(raw_payload.get("State") or raw_payload.get("state") or "") in EXCEPTION_TRACKING_STATES
    return LogisticsTrackingResult(
        company_code=company_code,
        tracking_no=tracking_no,
        tracks=tracks,
        latest_status=latest_status or "in_transit",
        signed=signed,
        exception=exception,
        estimated_delivery_text=_resolve_estimated_delivery_text(raw_payload, tracks, signed=signed),
        raw=raw_payload,
    )


def _cache_key(company_code: str, tracking_no: str) -> str:
    return f"logistics_tracking:{company_code.upper()}:{tracking_no.upper()}"


def _serialize_tracking_result(result: LogisticsTrackingResult) -> dict[str, Any]:
    return {
        "company_code": result.company_code,
        "tracking_no": result.tracking_no,
        "tracks": result.tracks,
        "latest_status": result.latest_status,
        "signed": result.signed,
        "exception": result.exception,
        "estimated_delivery_text": result.estimated_delivery_text,
        "raw": result.raw,
    }


def _deserialize_tracking_result(payload: dict[str, Any]) -> LogisticsTrackingResult:
    return LogisticsTrackingResult(
        company_code=str(payload.get("company_code") or ""),
        tracking_no=str(payload.get("tracking_no") or ""),
        tracks=list(payload.get("tracks") or []),
        latest_status=str(payload.get("latest_status") or "in_transit"),
        signed=bool(payload.get("signed")),
        exception=bool(payload.get("exception")),
        estimated_delivery_text=payload.get("estimated_delivery_text"),
        raw=dict(payload.get("raw") or {}),
    )


def query_tracking(company_code: str, tracking_no: str, *, force_refresh: bool = False) -> LogisticsTrackingResult:
    cache_key = _cache_key(company_code, tracking_no)
    if force_refresh:
        delete_keys(cache_key)
    else:
        cached = get_json(cache_key)
        if cached:
            return _deserialize_tracking_result(cached)
    provider = settings.logistics_tracking_provider.lower()
    if (
        provider == "mock"
        or not settings.logistics_tracking_ebusiness_id
        or not settings.logistics_tracking_api_key
    ):
        result = _build_mock_tracks(tracking_no, company_code)
        set_json(cache_key, _serialize_tracking_result(result), ttl_seconds=120)
        return result

    request_data = json.dumps(
        {"OrderCode": "", "ShipperCode": company_code, "LogisticCode": tracking_no},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    form_data = {
        "RequestData": quote_plus(request_data),
        "EBusinessID": settings.logistics_tracking_ebusiness_id,
        "RequestType": "1002",
        "DataSign": quote_plus(_md5_base64(f"{request_data}{settings.logistics_tracking_api_key}")),
        "DataType": "2",
    }
    try:
        with httpx.Client(timeout=settings.logistics_tracking_request_timeout_seconds) as client:
            response = client.post(settings.logistics_tracking_endpoint, data=form_data)
            response.raise_for_status()
            remote = response.json()
    except Exception as exc:  # pragma: no cover - network failures depend on environment
        raise HTTPException(status_code=502, detail=f"物流轨迹查询失败: {exc}") from exc
    result = _normalize_result(company_code=company_code, tracking_no=tracking_no, raw_payload=remote)
    set_json(cache_key, _serialize_tracking_result(result), ttl_seconds=300)
    return result


def _verify_custom_signature(headers: dict[str, str], raw_body: bytes) -> bool:
    secret = settings.logistics_tracking_callback_secret
    if not secret:
        return True
    normalized_headers = {key.lower(): value for key, value in headers.items()}
    signature = normalized_headers.get("x-logistics-signature")
    if not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)


def parse_tracking_callback(payload: dict[str, Any], headers: dict[str, str], raw_body: bytes = b"") -> LogisticsTrackingResult:
    normalized_payload = payload
    request_data = payload.get("RequestData")
    data_sign = payload.get("DataSign")
    if request_data:
        api_key = settings.logistics_tracking_api_key
        if api_key and data_sign:
            expected_sign = _md5_base64(f"{request_data}{api_key}")
            if data_sign != expected_sign and data_sign != quote_plus(expected_sign):
                raise HTTPException(status_code=400, detail="物流回调签名校验失败")
        normalized_payload = json.loads(str(request_data))
    elif raw_body and not _verify_custom_signature(headers, raw_body):
        raise HTTPException(status_code=400, detail="物流回调签名校验失败")

    result = _normalize_result(
        company_code=str(
            normalized_payload.get("ShipperCode")
            or normalized_payload.get("shipper_code")
            or normalized_payload.get("company_code")
            or ""
        ),
        tracking_no=str(
            normalized_payload.get("LogisticCode")
            or normalized_payload.get("tracking_no")
            or normalized_payload.get("waybill_code")
            or ""
        ),
        raw_payload=normalized_payload,
    )
    event_id = (
        str(normalized_payload.get("CallbackID") or normalized_payload.get("event_id") or "")
        or f"{result.company_code}:{result.tracking_no}:{result.latest_status}:{result.tracks[-1]['time'] if result.tracks else uuid4().hex}"
    )
    replayed = remember_once(
        f"logistics_callback:{event_id}",
        ttl_seconds=settings.logistics_tracking_callback_replay_ttl_seconds,
    )
    if replayed is None:
        raise HTTPException(status_code=503, detail="物流回调防重服务不可用")
    if not replayed:
        raise HTTPException(status_code=409, detail="物流回调重复提交")
    return result
