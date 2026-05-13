from __future__ import annotations

from pathlib import Path

from app.core.config import settings
from app.schemas.asset import AssetAuditDigestResponse
from app.services import notifications
from app.services import object_storage


def build_digest() -> AssetAuditDigestResponse:
    return AssetAuditDigestResponse(
        generated_at="2026-05-09T09:00:00+00:00",
        hot_threshold=3,
        severity="warning",
        recipients=["ops@example.com", "dev@example.com"],
        title="[资产巡检] 共 2 项异常，严重 1 项",
        summary_text="通知接收人: ops@example.com, dev@example.com",
        report_markdown="# 资产巡检日报\n\n- [warning] orphan_in_storage",
    )


def test_send_asset_audit_digest_webhook(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(settings, "asset_audit_webhook_enabled", True)
    monkeypatch.setattr(settings, "asset_audit_webhook_url", "https://hooks.example.com/asset-audit")
    monkeypatch.setattr(settings, "asset_audit_webhook_timeout_seconds", 12)
    monkeypatch.setattr(settings, "asset_audit_webhook_auth_header", "X-Webhook-Token")
    monkeypatch.setattr(settings, "asset_audit_webhook_auth_token", "secret-token")
    monkeypatch.setattr(settings, "asset_audit_webhook_max_retries", 1)
    monkeypatch.setattr(settings, "asset_audit_webhook_backoff_seconds", 0)
    monkeypatch.setattr(settings, "payment_asset_storage_root", str(tmp_path))
    monkeypatch.setattr(object_storage, "get_object_storage_driver", lambda: "filesystem")

    captured: dict[str, object] = {}

    class DummyResponse:
        status_code = 202

        def raise_for_status(self) -> None:
            return None

    class DummyClient:
        def __init__(self, *, timeout: int) -> None:
            captured["timeout"] = timeout

        def __enter__(self) -> "DummyClient":
            return self

        def __exit__(self, exc_type, exc, tb) -> bool:
            return False

        def post(self, url: str, *, json: dict, headers: dict) -> DummyResponse:
            captured["url"] = url
            captured["json"] = json
            captured["headers"] = headers
            return DummyResponse()

    monkeypatch.setattr(notifications.httpx, "Client", DummyClient)

    result = notifications.send_asset_audit_digest_webhook(build_digest())
    assert result["delivered"] is True
    assert result["status_code"] == 202
    assert result["attempt_count"] == 1
    assert captured["timeout"] == 12
    assert captured["url"] == "https://hooks.example.com/asset-audit"
    assert captured["json"]["event"] == "asset_audit_digest"
    assert captured["json"]["severity"] == "warning"
    assert captured["headers"]["X-Webhook-Token"] == "secret-token"
    assert result["record_object_key"].startswith("_ops/asset-audit-deliveries/")

    latest = notifications.get_latest_asset_audit_delivery_record()
    assert latest is not None
    assert latest.delivered is True
    assert latest.status_code == 202


def test_send_asset_audit_digest_webhook_retries_and_persists_failure(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(settings, "asset_audit_webhook_enabled", True)
    monkeypatch.setattr(settings, "asset_audit_webhook_url", "https://hooks.example.com/asset-audit")
    monkeypatch.setattr(settings, "asset_audit_webhook_max_retries", 2)
    monkeypatch.setattr(settings, "asset_audit_webhook_backoff_seconds", 0)
    monkeypatch.setattr(settings, "payment_asset_storage_root", str(tmp_path))
    monkeypatch.setattr(object_storage, "get_object_storage_driver", lambda: "filesystem")

    class DummyClient:
        def __init__(self, *, timeout: int) -> None:
            del timeout

        def __enter__(self) -> "DummyClient":
            return self

        def __exit__(self, exc_type, exc, tb) -> bool:
            return False

        def post(self, url: str, *, json: dict, headers: dict):
            del url, json, headers
            raise RuntimeError("webhook unavailable")

    monkeypatch.setattr(notifications.httpx, "Client", DummyClient)

    result = notifications.send_asset_audit_digest_webhook(build_digest())
    assert result["delivered"] is False
    assert result["attempt_count"] == 3
    assert len(result["attempts"]) == 3
    assert all(item["delivered"] is False for item in result["attempts"])

    history = notifications.list_asset_audit_delivery_records(limit=5)
    assert history
    assert history[0].delivered is False
    assert history[0].attempt_count == 3


def test_send_asset_audit_digest_webhook_skips_when_disabled(monkeypatch) -> None:
    monkeypatch.setattr(settings, "asset_audit_webhook_enabled", False)
    monkeypatch.setattr(settings, "asset_audit_webhook_url", None)

    result = notifications.send_asset_audit_digest_webhook(build_digest())
    assert result["delivered"] is False
    assert result["channel"] == "webhook"
