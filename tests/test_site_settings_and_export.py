from __future__ import annotations

from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.init_data import build_login_schema
from tests.test_page_publish_snapshot import auth_headers, build_navigation, build_schema


def test_login_seed_schema_uses_supported_component_types() -> None:
    schema = build_login_schema()
    children = {item["id"]: item for item in schema["children"]}

    assert children["login_desc"]["type"] == "Text"
    assert children["login_panel_core"]["type"] == "LoginPanel"
    assert children["login_panel_core"]["props"]["identifierPlaceholder"] == "请输入用户名或邮箱"


def test_site_settings_round_trip(client: TestClient) -> None:
    headers = auth_headers(client)

    get_resp = client.get("/api/settings/page-preview/site-editor", headers=headers)
    assert get_resp.status_code == 200
    body = get_resp.json()
    assert body["route_bindings"][0]["slug"] == "home"
    assert body["legal_documents"]["userAgreement"]["title"] == "用户协议"
    assert any(item["slug"] == "product-detail" for item in body["route_bindings"])
    assert any(item["slug"] == "order-list" for item in body["route_bindings"])
    assert any(item["slug"] == "order-detail" for item in body["route_bindings"])
    assert any(item["slug"] == "order-checkout" for item in body["route_bindings"])
    assert any(item["slug"] == "after-sale-list" for item in body["route_bindings"])
    assert any(item["slug"] == "after-sale-detail" for item in body["route_bindings"])
    assert any(item["slug"] == "after-sale-apply" for item in body["route_bindings"])
    assert any(item["slug"] == "return-shipment" for item in body["route_bindings"])
    assert any(item["slug"] == "coupons" for item in body["route_bindings"])
    assert any(item["slug"] == "favorites" for item in body["route_bindings"])
    assert any(item["slug"] == "address-book" for item in body["route_bindings"])
    assert any(item["slug"] == "address-editor" for item in body["route_bindings"])
    assert any(item["slug"] == "review-submit" for item in body["route_bindings"])
    assert any(item["slug"] == "profile-editor" for item in body["route_bindings"])
    assert any(item["slug"] == "feedback" for item in body["route_bindings"])

    updated_payload = {
        **body,
        "theme": {
            **body["theme"],
            "primaryColor": "#1677ff",
        },
        "app_shell": {
            **body["app_shell"],
            "headerTitle": "全站动态商城",
        },
        "legal_documents": {
            **body["legal_documents"],
            "privacyPolicy": {
                "title": "隐私政策",
                "content": "这里是新的隐私政策内容。",
            },
        },
        "route_bindings": [
            *body["route_bindings"],
            {
                "key": "member-center",
                "path": "/pages/runtime/index",
                "slug": "member-center",
                "title": "个人中心",
                "enabled": True,
            },
        ],
    }
    update_resp = client.put("/api/settings/page-preview/site-editor", json=updated_payload, headers=headers)
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["theme"]["primaryColor"] == "#1677ff"
    assert updated["app_shell"]["headerTitle"] == "全站动态商城"
    assert updated["legal_documents"]["privacyPolicy"]["content"] == "这里是新的隐私政策内容。"

    public_resp = client.get("/api/pages/site-settings/published")
    assert public_resp.status_code == 200
    public_payload = public_resp.json()
    assert public_payload["theme"]["primaryColor"] == "#1677ff"
    assert public_payload["legal_documents"]["privacyPolicy"]["content"] == "这里是新的隐私政策内容。"
    assert any(item["path"] == "/pages/runtime/index" for item in public_payload["route_bindings"])


def test_client_export_bundle_contains_site_config(client: TestClient, tmp_path: Path) -> None:
    headers = auth_headers(client)
    template_dir = tmp_path / "storefront-template"
    (template_dir / "src" / "config").mkdir(parents=True)
    (template_dir / "src" / "main.ts").write_text("console.log('template');\n", encoding="utf-8")
    (template_dir / "package.json").write_text('{"name":"export-template"}\n', encoding="utf-8")

    original_template_dir = settings.export_client_template_dir
    original_api_base_url = settings.export_client_api_base_url
    settings.export_client_template_dir = str(template_dir)
    settings.export_client_api_base_url = "https://api.example.com/api"

    try:
        site_settings_resp = client.get("/api/settings/page-preview/site-editor", headers=headers)
        payload = site_settings_resp.json()
        payload["app_shell"]["headerTitle"] = "导出站点包"
        update_site_resp = client.put("/api/settings/page-preview/site-editor", json=payload, headers=headers)
        assert update_site_resp.status_code == 200

        create_resp = client.post(
            "/api/pages",
            json={
                "name": "导出首页",
                "slug": "export-home",
                "terminal_type": "mobile",
                "page_schema": build_schema("导出页面"),
                "navigation": build_navigation("首页", "#1677ff"),
            },
            headers=headers,
        )
        assert create_resp.status_code == 200
        page = create_resp.json()

        publish_resp = client.post(f"/api/pages/{page['id']}/publish", headers=headers)
        assert publish_resp.status_code == 200

        export_resp = client.post("/api/export/client", json={"slugs": ["export-home"]}, headers=headers)
        assert export_resp.status_code == 200

        archive = ZipFile(BytesIO(export_resp.content))
        names = set(archive.namelist())
        assert "src/config/site.js" in names
        assert "src/config/pagePayloads.js" in names
        assert "src/config/api.js" in names
        assert "导出站点包" in archive.read("src/config/site.js").decode("utf-8")
        assert "用户协议" in archive.read("src/config/site.js").decode("utf-8")
        assert "product-detail" in archive.read("src/config/site.js").decode("utf-8")
        assert "order-list" in archive.read("src/config/site.js").decode("utf-8")
        assert "order-detail" in archive.read("src/config/site.js").decode("utf-8")
        assert "order-checkout" in archive.read("src/config/site.js").decode("utf-8")
        assert "after-sale-list" in archive.read("src/config/site.js").decode("utf-8")
        assert "after-sale-detail" in archive.read("src/config/site.js").decode("utf-8")
        assert "after-sale-apply" in archive.read("src/config/site.js").decode("utf-8")
        assert "return-shipment" in archive.read("src/config/site.js").decode("utf-8")
        assert "coupons" in archive.read("src/config/site.js").decode("utf-8")
        assert "favorites" in archive.read("src/config/site.js").decode("utf-8")
        assert "address-book" in archive.read("src/config/site.js").decode("utf-8")
        assert "address-editor" in archive.read("src/config/site.js").decode("utf-8")
        assert "review-submit" in archive.read("src/config/site.js").decode("utf-8")
        assert "profile-editor" in archive.read("src/config/site.js").decode("utf-8")
        assert "feedback" in archive.read("src/config/site.js").decode("utf-8")
        assert "export-home" in archive.read("src/config/pagePayloads.js").decode("utf-8")
        assert "https://api.example.com/api" in archive.read("src/config/api.js").decode("utf-8")
    finally:
        settings.export_client_template_dir = original_template_dir
        settings.export_client_api_base_url = original_api_base_url
