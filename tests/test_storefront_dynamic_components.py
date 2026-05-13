from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.entities import FormSubmission, Page, PageTemplate


def auth_headers(
    client: TestClient,
    *,
    username: str,
    email: str,
    phone: str,
    password: str = "Admin12345",
) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "phone": phone,
            "password": password,
        },
    )
    assert register_resp.status_code == 200

    login_resp = client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
    )
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def create_coupon_template(client: TestClient, headers: dict[str, str]) -> dict:
    response = client.post(
        "/api/marketing/coupon-templates",
        json={
            "name": "店铺装修领券",
            "type": "discount",
            "value": "12.00",
            "min_order_amount": "99.00",
            "valid_days": 7,
            "total_quantity": 50,
            "per_user_limit": 1,
            "goods_scope": "all",
            "description": "运行时领券测试",
            "enabled": True,
        },
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()


def test_form_submission_endpoint_persists_payload(client: TestClient) -> None:
    session_factory = app.state.testing_session_factory
    with session_factory() as db:
        page = db.scalar(select(Page).where(Page.slug == "home"))
        assert page is not None

    payload = {
        "page_id": page.id,
        "page_slug": "home",
        "form_id": "form_runtime_1",
        "form_title": "报名表单",
        "data": {
            "name": "张三",
            "phone": "13800000000",
            "interests": ["新品", "优惠券"],
        },
    }

    response = client.post("/api/form-submissions", json=payload)
    assert response.status_code == 201
    body = response.json()
    assert body["page_slug"] == payload["page_slug"]
    assert body["form_id"] == payload["form_id"]
    assert body["data"] == payload["data"]

    with session_factory() as db:
        saved = db.scalar(select(FormSubmission).where(FormSubmission.form_id == payload["form_id"]))
        assert saved is not None
        assert saved.page_id == payload["page_id"]
        assert saved.page_slug == payload["page_slug"]
        assert saved.form_title == payload["form_title"]
        assert saved.data == payload["data"]


def test_form_submission_requires_page_id(client: TestClient) -> None:
    response = client.post(
        "/api/form-submissions",
        json={
            "page_slug": "home",
            "form_id": "form_runtime_missing_page_id",
            "data": {"name": "张三"},
        },
    )
    assert response.status_code == 422


def test_form_submission_rejects_unknown_page_id(client: TestClient) -> None:
    response = client.post(
        "/api/form-submissions",
        json={
            "page_id": 999999,
            "page_slug": "missing-page",
            "form_id": "form_runtime_missing_page",
            "data": {"name": "张三"},
        },
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Page not found"


def test_demo_storefront_pages_are_seeded_with_templates(client: TestClient) -> None:
    session_factory = app.state.testing_session_factory
    with session_factory() as db:
        seeded_pages = db.scalars(select(Page).where(Page.slug.in_(("home", "category", "activity")))).all()
        assert {page.slug for page in seeded_pages} == {"home", "category", "activity"}
        assert all(page.status.value == "published" for page in seeded_pages)
        assert all(page.page_schema for page in seeded_pages)

        templates = db.scalars(select(PageTemplate).where(PageTemplate.name.in_(("首页模板", "分类页模板", "春季上新模板")))).all()
        assert {template.name for template in templates} == {"首页模板", "分类页模板", "春季上新模板"}


def test_storefront_coupon_detail_and_claim(client: TestClient) -> None:
    admin_headers = auth_headers(
        client,
        username="storefront-admin",
        email="storefront-admin@example.com",
        phone="13800000881",
    )
    template = create_coupon_template(client, admin_headers)

    member_headers = auth_headers(
        client,
        username="storefront-member",
        email="storefront-member@example.com",
        phone="13800000882",
    )

    detail_resp = client.get(f"/api/store/coupon-templates/{template['id']}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["id"] == template["id"]
    assert detail["name"] == template["name"]
    assert detail["enabled"] is True

    claim_resp = client.post(f"/api/store/coupon-templates/{template['id']}/claim", headers=member_headers)
    assert claim_resp.status_code == 200
    claimed = claim_resp.json()
    assert claimed["template_id"] == template["id"]
    assert claimed["template_name"] == template["name"]
    assert claimed["customer_id"] > 0

    second_claim_resp = client.post(f"/api/store/coupon-templates/{template['id']}/claim", headers=member_headers)
    assert second_claim_resp.status_code == 400
    assert "exceeds per-user limit" in second_claim_resp.json()["detail"]


def test_page_preview_settings_and_draft_preview_session(client: TestClient) -> None:
    headers = auth_headers(
        client,
        username="page-preview-admin",
        email="page-preview-admin@example.com",
        phone="13800000883",
    )
    page_payload = {
        "name": "活动草稿页",
        "slug": "campaign-preview",
        "terminal_type": "mobile",
        "page_schema": {
            "id": "page_campaign_preview",
            "type": "Page",
            "props": {},
            "style": {},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
            "children": [
                {
                    "id": "text_1",
                    "type": "Text",
                    "props": {"text": "草稿预览内容"},
                    "style": {},
                    "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
                    "children": [],
                }
            ],
        },
        "navigation": {"tabs": [], "activeColor": "#1677ff", "inactiveColor": "#8c8c8c", "defaultActive": 0, "backgroundColor": "#ffffff"},
    }
    create_resp = client.post("/api/pages", json=page_payload, headers=headers)
    assert create_resp.status_code == 200
    created_page = create_resp.json()

    settings_resp = client.put(
        "/api/settings/page-preview",
        json={"h5_base_url": "https://h5.example.com/storefront/", "preview_token_ttl_seconds": 900},
        headers=headers,
    )
    assert settings_resp.status_code == 200
    assert settings_resp.json()["h5_base_url"] == "https://h5.example.com/storefront"
    assert settings_resp.json()["preview_token_ttl_seconds"] == 900

    preview_session_resp = client.post(f"/api/pages/{created_page['id']}/preview-session", headers=headers)
    assert preview_session_resp.status_code == 200
    preview_session = preview_session_resp.json()
    assert preview_session["preview_url"] == f"https://h5.example.com/storefront/#/pages/preview/index?previewToken={preview_session['preview_token']}"
    assert preview_session["preview_path"] == f"/#/pages/preview/index?previewToken={preview_session['preview_token']}"

    preview_page_resp = client.get(f"/api/pages/preview/{preview_session['preview_token']}")
    assert preview_page_resp.status_code == 200
    preview_page = preview_page_resp.json()
    assert preview_page["source"] == "preview"
    assert preview_page["id"] == created_page["id"]
    assert preview_page["slug"] == created_page["slug"]
    assert preview_page["schema"]["children"][0]["props"]["text"] == "草稿预览内容"


def test_page_preview_session_uses_latest_saved_draft(client: TestClient) -> None:
    headers = auth_headers(
        client,
        username="page-preview-editor",
        email="page-preview-editor@example.com",
        phone="13800000884",
    )
    page_payload = {
        "name": "实时装修页",
        "slug": "live-draft-page",
        "terminal_type": "mobile",
        "page_schema": {
            "id": "page_live_draft",
            "type": "Page",
            "props": {},
            "style": {},
            "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
            "children": [
                {
                    "id": "text_original",
                    "type": "Text",
                    "props": {"text": "原始内容"},
                    "style": {},
                    "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
                    "children": [],
                }
            ],
        },
        "navigation": None,
    }
    create_resp = client.post("/api/pages", json=page_payload, headers=headers)
    assert create_resp.status_code == 200
    page_id = create_resp.json()["id"]

    preview_session_resp = client.post(f"/api/pages/{page_id}/preview-session", headers=headers)
    assert preview_session_resp.status_code == 200
    preview_token = preview_session_resp.json()["preview_token"]

    initial_preview_resp = client.get(f"/api/pages/preview/{preview_token}")
    assert initial_preview_resp.status_code == 200
    assert initial_preview_resp.json()["schema"]["children"][0]["props"]["text"] == "原始内容"

    session_factory = app.state.testing_session_factory
    with session_factory() as db:
        page = db.get(Page, page_id)
        assert page is not None
        updated_schema = dict(page.page_schema)
        updated_children = list(updated_schema["children"])
        updated_first_child = dict(updated_children[0])
        updated_props = dict(updated_first_child["props"])
        updated_props["text"] = "保存后的最新内容"
        updated_first_child["props"] = updated_props
        updated_children[0] = updated_first_child
        updated_schema["children"] = updated_children
        page.page_schema = updated_schema
        db.add(page)
        db.commit()

    preview_page_resp = client.get(f"/api/pages/preview/{preview_token}")
    assert preview_page_resp.status_code == 200
    assert preview_page_resp.json()["schema"]["children"][0]["props"]["text"] == "保存后的最新内容"
