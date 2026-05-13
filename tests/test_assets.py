from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.services.object_storage import build_public_url, put_text_object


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

    login_resp = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "Admin12345"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_list_and_delete_product_assets(client: TestClient) -> None:
    headers = auth_headers(client)
    referenced_key = "products/referenced-image.png"
    orphan_key = "products/orphan-image.png"
    put_text_object(referenced_key, "referenced")
    put_text_object(orphan_key, "orphan")

    category_resp = client.post(
        "/api/product-categories",
        json={"name": "Books", "code": "books"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category_id = category_resp.json()["id"]

    create_resp = client.post(
        "/api/products",
        json={
            "category_id": category_id,
            "name": "Asset Product",
            "slug": "asset-product",
            "price": "9.90",
            "stock": 3,
            "cover_image": build_public_url(referenced_key),
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert create_resp.status_code == 200

    list_resp = client.get("/api/assets?asset_type=product_image", headers=headers)
    assert list_resp.status_code == 200
    payload = list_resp.json()
    items = {item["object_key"]: item for item in payload["items"]}
    assert items[referenced_key]["is_referenced"] is True
    assert items[referenced_key]["reference_count"] == 1
    assert items[orphan_key]["is_referenced"] is False

    paged_resp = client.get(
        "/api/assets?asset_type=product_image&sort_by=reference_count&sort_order=desc&page=1&page_size=1&keyword=products/",
        headers=headers,
    )
    assert paged_resp.status_code == 200
    paged_body = paged_resp.json()
    assert paged_body["total"] >= 2
    assert paged_body["page"] == 1
    assert paged_body["page_size"] == 1
    assert len(paged_body["items"]) == 1
    assert paged_body["items"][0]["object_key"] == referenced_key

    export_resp = client.get(
        "/api/assets/export/references?asset_type=product_image&keyword=products/&include_unreferenced=true",
        headers=headers,
    )
    assert export_resp.status_code == 200
    export_body = export_resp.json()
    referenced_rows = [row for row in export_body["rows"] if row["object_key"] == referenced_key]
    orphan_rows = [row for row in export_body["rows"] if row["object_key"] == orphan_key]
    assert referenced_rows
    assert referenced_rows[0]["resource_type"] == "product"
    assert orphan_rows
    assert orphan_rows[0]["resource_type"] is None

    delete_resp = client.delete(f"/api/assets/product_image/{orphan_key}", headers=headers)
    assert delete_resp.status_code == 200
    assert delete_resp.json()["deleted"] is True

    conflict_resp = client.delete(f"/api/assets/product_image/{referenced_key}", headers=headers)
    assert conflict_resp.status_code == 409

    precheck_resp = client.get(f"/api/assets/product_image/{referenced_key}/precheck-delete", headers=headers)
    assert precheck_resp.status_code == 200
    precheck_body = precheck_resp.json()
    assert precheck_body["can_delete"] is False
    assert precheck_body["reference_count"] == 1

    stats_resp = client.get("/api/assets/stats", headers=headers)
    assert stats_resp.status_code == 200
    stats_body = stats_resp.json()
    product_bucket = next(item for item in stats_body["buckets"] if item["asset_type"] == "product_image")
    assert product_bucket["referenced_objects"] >= 1
    assert product_bucket["unreferenced_objects"] >= 0
    assert product_bucket["total_bytes"] >= 0


def test_list_payment_credential_assets(client: TestClient) -> None:
    headers = auth_headers(client)

    create_resp = client.post(
        "/api/payment-configs",
        json={
            "channel": "wechat_pay",
            "merchant_name": "Asset Merchant",
            "merchant_id": "asset-merchant-001",
            "callback_url": "https://example.com/api/payment/callback/wechat_pay",
            "is_sandbox": True,
        },
        headers=headers,
    )
    assert create_resp.status_code == 200
    config_id = create_resp.json()["id"]

    upload_resp = client.post(
        f"/api/payment-configs/{config_id}/credentials",
        data={"field_name": "private_key", "storage_mode": "object", "secret_text": "private-key-content"},
        headers=headers,
    )
    assert upload_resp.status_code == 200
    object_key = upload_resp.json()["object_key"]

    list_resp = client.get("/api/assets?asset_type=payment_credential", headers=headers)
    assert list_resp.status_code == 200
    payload = list_resp.json()
    items = {item["object_key"]: item for item in payload["items"]}
    assert object_key in items
    assert items[object_key]["is_referenced"] is True
    assert items[object_key]["metadata"]["merchant_id"] == "asset-merchant-001"
    assert items[object_key]["references"][0]["field_name"] == "private_key"


def test_list_page_media_assets(client: TestClient) -> None:
    headers = auth_headers(client)
    banner_key = "pages/home-banner.png"
    slide_key = "pages/carousel-1.png"
    preview_key = "pages/template-preview.png"
    put_text_object(banner_key, "banner")
    put_text_object(slide_key, "slide")
    put_text_object(preview_key, "preview")

    page_schema = {
        "id": "root",
        "type": "Page",
        "props": {},
        "style": {},
        "layout": {},
        "children": [
            {
                "id": "hero-image",
                "type": "Image",
                "props": {"src": build_public_url(banner_key), "alt": "Banner"},
                "style": {"width": "100%"},
                "layout": {"x": 0, "y": 0, "w": 24, "h": 6},
                "children": [],
            },
            {
                "id": "hero-carousel",
                "type": "Carousel",
                "props": {"slides": [{"src": build_public_url(slide_key)}]},
                "style": {},
                "layout": {"x": 0, "y": 6, "w": 24, "h": 6},
                "children": [],
            },
        ],
    }

    page_resp = client.post(
        "/api/pages",
        json={"name": "Home", "slug": "home-page", "page_schema": page_schema, "terminal_type": "web"},
        headers=headers,
    )
    assert page_resp.status_code == 200
    page_id = page_resp.json()["id"]

    publish_resp = client.post(f"/api/pages/{page_id}/publish", headers=headers)
    assert publish_resp.status_code == 200

    template_resp = client.post(
        "/api/templates",
        json={"name": "Home Template", "source_page_id": page_id, "preview_image": build_public_url(preview_key)},
        headers=headers,
    )
    assert template_resp.status_code == 200

    list_resp = client.get("/api/assets?asset_type=page_media", headers=headers)
    assert list_resp.status_code == 200
    items = {item["object_key"]: item for item in list_resp.json()["items"]}
    assert items[banner_key]["is_referenced"] is True
    assert any(ref["resource_type"] == "page" and ref["field_name"] == "page_schema" for ref in items[banner_key]["references"])
    assert any(ref["resource_type"] == "page" and ref["field_name"] == "published_schema" for ref in items[banner_key]["references"])
    assert items[slide_key]["is_referenced"] is True
    assert any(ref["resource_type"] == "template" and ref["field_name"] == "template_schema" for ref in items[slide_key]["references"])
    assert items[preview_key]["is_referenced"] is True
    assert any(ref["resource_type"] == "template" and ref["field_name"] == "preview_image" for ref in items[preview_key]["references"])

    precheck_resp = client.get(f"/api/assets/page_media/{banner_key}/precheck-delete", headers=headers)
    assert precheck_resp.status_code == 200
    assert precheck_resp.json()["can_delete"] is False

    filtered_resp = client.get(
        "/api/assets?asset_type=page_media&keyword=template&sort_by=object_key&sort_order=asc&page=1&page_size=10",
        headers=headers,
    )
    assert filtered_resp.status_code == 200
    filtered_items = filtered_resp.json()["items"]
    assert any(item["object_key"] == preview_key for item in filtered_items)

    export_resp = client.get(
        "/api/assets/export/references?asset_type=page_media&keyword=pages/&include_unreferenced=false",
        headers=headers,
    )
    assert export_resp.status_code == 200
    export_rows = export_resp.json()["rows"]
    assert any(row["resource_type"] == "page" and row["field_name"] == "page_schema" for row in export_rows)
    assert any(row["resource_type"] == "template" and row["field_name"] == "preview_image" for row in export_rows)


def test_asset_audit_and_latest_endpoint(client: TestClient, monkeypatch, tmp_path: Path) -> None:
    headers = auth_headers(client)
    hot_key = "products/hot-image.png"
    orphan_key = "products/orphan-audit.png"
    missing_key = "products/missing-image.png"
    put_text_object(hot_key, "hot")
    put_text_object(orphan_key, "orphan")

    category_resp = client.post(
        "/api/product-categories",
        json={"name": "Audit", "code": "audit"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category_id = category_resp.json()["id"]

    create_resp = client.post(
        "/api/products",
        json={
            "category_id": category_id,
            "name": "Audit Product",
            "slug": "audit-product",
            "price": "19.90",
            "stock": 5,
            "cover_image": build_public_url(hot_key),
            "images": [build_public_url(hot_key), build_public_url(hot_key), build_public_url(missing_key)],
            "status": "active",
        },
        headers=headers,
    )
    assert create_resp.status_code == 200

    audit_resp = client.get("/api/assets/audit?asset_type=product_image&hot_threshold=3", headers=headers)
    assert audit_resp.status_code == 200
    audit_body = audit_resp.json()
    assert audit_body["summary"]["orphan_in_storage"] >= 1
    assert audit_body["summary"]["missing_object"] >= 1
    assert audit_body["summary"]["hot_reference"] >= 1
    issue_types = {issue["issue_type"] for issue in audit_body["issues"]}
    assert {"orphan_in_storage", "missing_object", "hot_reference"}.issubset(issue_types)

    from app.api.v1 import assets as assets_api

    monkeypatch.setattr(assets_api, "get_json", lambda key: audit_body)
    latest_resp = client.get("/api/assets/audit/latest", headers=headers)
    assert latest_resp.status_code == 200
    assert latest_resp.json()["summary"] == audit_body["summary"]

    critical_resp = client.get("/api/assets/audit?asset_type=product_image&hot_threshold=3&severity=critical", headers=headers)
    assert critical_resp.status_code == 200
    critical_body = critical_resp.json()
    assert critical_body["summary"]["missing_object"] >= 1
    assert critical_body["summary"]["orphan_in_storage"] == 0
    assert all(issue["severity"] == "critical" for issue in critical_body["issues"])

    history_payload = {"entries": [audit_body, critical_body]}
    monkeypatch.setattr(assets_api, "get_json", lambda key: history_payload if key.endswith(":history") else audit_body)
    history_resp = client.get("/api/assets/audit/history?limit=2&severity=critical", headers=headers)
    assert history_resp.status_code == 200
    history_body = history_resp.json()
    assert history_body["total"] == 2
    assert all(all(issue["severity"] == "critical" for issue in entry["issues"]) for entry in history_body["entries"])

    grouped_resp = client.get("/api/assets/audit/groups?group_by=business_module&asset_type=product_image&hot_threshold=3", headers=headers)
    assert grouped_resp.status_code == 200
    grouped_body = grouped_resp.json()
    assert grouped_body["group_by"] == "business_module"
    assert any(group["key"] == "product_catalog" for group in grouped_body["groups"])

    preview_resp = client.get("/api/assets/audit/report-preview?asset_type=product_image&hot_threshold=3&severity=critical", headers=headers)
    assert preview_resp.status_code == 200
    preview_body = preview_resp.json()
    assert preview_body["severity"] == "critical"
    assert "资产巡检日报" in preview_body["report_markdown"]
    assert "通知接收人" in preview_body["summary_text"]

    monkeypatch.setattr(assets_api, "get_json", lambda key: audit_body)
    default_preview_resp = client.get("/api/assets/audit/latest/report-preview", headers=headers)
    assert default_preview_resp.status_code == 200
    default_preview_body = default_preview_resp.json()
    assert default_preview_body["severity"] == "warning"
    assert "[warning]" in default_preview_body["report_markdown"]

    latest_preview_resp = client.get("/api/assets/audit/latest/report-preview?severity=warning", headers=headers)
    assert latest_preview_resp.status_code == 200
    latest_preview_body = latest_preview_resp.json()
    assert latest_preview_body["severity"] == "warning"
    assert latest_preview_body["title"].startswith("[资产巡检]")

    from app.services import notifications

    monkeypatch.setattr(notifications.settings, "payment_asset_storage_root", str(tmp_path))
    monkeypatch.setattr(notifications.settings, "asset_audit_webhook_enabled", True)
    monkeypatch.setattr(notifications.settings, "asset_audit_webhook_url", "https://hooks.example.com/asset-audit")
    monkeypatch.setattr(notifications.settings, "asset_audit_webhook_max_retries", 1)
    monkeypatch.setattr(notifications.settings, "asset_audit_webhook_backoff_seconds", 0)

    class DummyResponse:
        status_code = 202

        def raise_for_status(self) -> None:
            return None

    class DummyClient:
        def __init__(self, *, timeout: int) -> None:
            del timeout

        def __enter__(self) -> "DummyClient":
            return self

        def __exit__(self, exc_type, exc, tb) -> bool:
            return False

        def post(self, url: str, *, json: dict, headers: dict) -> DummyResponse:
            del url, json, headers
            return DummyResponse()

    monkeypatch.setattr(notifications.httpx, "Client", DummyClient)

    delivery_resp = client.get("/api/assets/audit/latest/report-preview", headers=headers)
    assert delivery_resp.status_code == 200
    delivery_payload = notifications.send_asset_audit_digest_webhook(
        notifications.AssetAuditDigestResponse.model_validate(delivery_resp.json())
    )
    assert delivery_payload["delivered"] is True

    latest_delivery_resp = client.get("/api/assets/audit/delivery/latest", headers=headers)
    assert latest_delivery_resp.status_code == 200
    latest_delivery_body = latest_delivery_resp.json()
    assert latest_delivery_body["delivered"] is True
    assert latest_delivery_body["status_code"] == 202

    history_delivery_resp = client.get("/api/assets/audit/delivery/history?limit=5", headers=headers)
    assert history_delivery_resp.status_code == 200
    history_delivery_body = history_delivery_resp.json()
    assert history_delivery_body["total"] >= 1
    assert history_delivery_body["items"][0]["channel"] == "webhook"
