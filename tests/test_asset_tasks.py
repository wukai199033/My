from __future__ import annotations

import os
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import settings
from app.services import object_storage
from app.services.object_storage import build_public_url, put_text_object
from app.tasks import asset_tasks
from app.tasks.asset_tasks import cleanup_stale_pending_payment_uploads
from app.tasks.asset_tasks import generate_asset_audit_digest
from app.tasks.asset_tasks import run_asset_health_audit
from app.tasks.asset_tasks import send_asset_audit_digest_notification
from app.tasks.celery_app import celery_app


def test_cleanup_stale_pending_payment_uploads(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "payment_asset_storage_root", str(tmp_path))
    monkeypatch.setattr(object_storage, "get_object_storage_driver", lambda: "filesystem")

    stale_path = tmp_path / "_pending" / "payment-configs" / "wechat_pay" / "merchant-1" / "stale.pem"
    stale_path.parent.mkdir(parents=True, exist_ok=True)
    stale_path.write_text("stale", encoding="utf-8")
    old_ts = time.time() - 7200
    os.utime(stale_path, (old_ts, old_ts))

    fresh_path = tmp_path / "_pending" / "payment-configs" / "wechat_pay" / "merchant-1" / "fresh.pem"
    fresh_path.write_text("fresh", encoding="utf-8")

    deleted = cleanup_stale_pending_payment_uploads(max_age_seconds=1800)
    assert deleted == 1
    assert not stale_path.exists()
    assert fresh_path.exists()


def auth_headers(client: TestClient) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": "admin",
            "email": "admin@example.com",
            "phone": "13800000000",
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": "admin", "password": "Admin12345"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_run_asset_health_audit_caches_snapshot(client: TestClient, monkeypatch) -> None:
    headers = auth_headers(client)
    put_text_object("products/task-orphan.png", "orphan")
    put_text_object("products/task-hot.png", "hot")

    category_resp = client.post(
        "/api/product-categories",
        json={"name": "Task Audit", "code": "task-audit"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category_id = category_resp.json()["id"]

    create_resp = client.post(
        "/api/products",
        json={
            "category_id": category_id,
            "name": "Task Audit Product",
            "slug": "task-audit-product",
            "price": "29.90",
            "stock": 2,
            "cover_image": build_public_url("products/task-hot.png"),
            "images": [build_public_url("products/task-hot.png")],
            "status": "active",
        },
        headers=headers,
    )
    assert create_resp.status_code == 200

    cache_capture: dict[str, dict] = {}
    monkeypatch.setattr(asset_tasks, "SessionLocal", client.app.state.testing_session_factory)
    monkeypatch.setattr(asset_tasks, "get_json", lambda key: cache_capture.get(key))
    monkeypatch.setattr(asset_tasks, "set_json", lambda key, value, ttl_seconds=900: cache_capture.__setitem__(key, value))

    payload = run_asset_health_audit(hot_threshold=2)
    assert payload["summary"]["orphan_in_storage"] >= 1
    assert payload["summary"]["hot_reference"] >= 1
    assert "asset-audit:latest" in cache_capture
    assert "asset-audit:history" in cache_capture
    assert len(cache_capture["asset-audit:history"]["entries"]) == 1

    digest_payload = generate_asset_audit_digest(hot_threshold=2)
    assert digest_payload["severity"] == "warning"
    assert "[warning]" in digest_payload["report_markdown"]
    assert "[info]" not in digest_payload["report_markdown"]

    digest_payload = generate_asset_audit_digest(hot_threshold=2, severity="warning")
    assert digest_payload["severity"] == "warning"
    assert digest_payload["title"].startswith("[资产巡检]")
    assert "资产巡检日报" in digest_payload["report_markdown"]

    monkeypatch.setattr(settings, "asset_audit_webhook_enabled", True)
    monkeypatch.setattr(settings, "asset_audit_webhook_url", "https://hooks.example.com/asset-audit")

    delivered: dict[str, dict] = {}

    def fake_send_webhook(digest) -> dict:
        delivered["digest"] = digest.model_dump(mode="json")
        return {"delivered": True, "channel": "webhook", "status_code": 202}

    monkeypatch.setattr(asset_tasks, "send_asset_audit_digest_webhook", fake_send_webhook)

    notification_payload = send_asset_audit_digest_notification(hot_threshold=2)
    assert notification_payload["delivery"]["delivered"] is True
    assert notification_payload["delivery"]["channel"] == "webhook"
    assert delivered["digest"]["severity"] == "warning"
    assert "[warning]" in delivered["digest"]["report_markdown"]


def test_celery_beat_schedule_contains_daily_asset_digest_job() -> None:
    schedule = celery_app.conf.beat_schedule["assets-daily-digest-webhook"]
    assert schedule["task"] == "assets.send_audit_digest_notification"
