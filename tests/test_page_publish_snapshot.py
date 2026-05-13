from __future__ import annotations

from fastapi.testclient import TestClient


def auth_headers(client: TestClient) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": "page-admin",
            "email": "page-admin@example.com",
            "phone": "13800000901",
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200

    login_resp = client.post(
        "/api/auth/login",
        json={"username": "page-admin", "password": "Admin12345"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def build_schema(text: str) -> dict:
    return {
        "id": "page_root",
        "type": "Page",
        "props": {"title": text},
        "style": {},
        "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
        "children": [
            {
                "id": "text_1",
                "type": "Text",
                "props": {"text": text},
                "style": {},
                "layout": {"x": 0, "y": 0, "w": 24, "h": 2},
                "children": [],
            }
        ],
    }


def build_navigation(label: str, active_color: str) -> dict:
    return {
        "tabs": [{"label": label, "icon": "home", "link": {"type": "page", "value": "/"}}],
        "activeColor": active_color,
        "inactiveColor": "#8c8c8c",
        "defaultActive": 0,
        "backgroundColor": "#ffffff",
    }


def test_draft_save_does_not_change_published_snapshot_until_republish(client: TestClient) -> None:
    headers = auth_headers(client)
    create_resp = client.post(
        "/api/pages",
        json={
            "name": "活动页",
            "slug": "campaign-home",
            "terminal_type": "mobile",
            "page_schema": build_schema("线上初版"),
            "navigation": build_navigation("首页", "#1677ff"),
        },
        headers=headers,
    )
    assert create_resp.status_code == 200
    page = create_resp.json()

    publish_resp = client.post(f"/api/pages/{page['id']}/publish", headers=headers)
    assert publish_resp.status_code == 200

    published_before = client.get("/api/pages/published/by-slug/campaign-home")
    assert published_before.status_code == 200
    published_before_body = published_before.json()
    assert published_before_body["slug"] == "campaign-home"
    assert published_before_body["schema"]["children"][0]["props"]["text"] == "线上初版"
    assert published_before_body["navigation"]["tabs"][0]["label"] == "首页"
    original_version = published_before_body["version"]

    save_draft_resp = client.put(
        f"/api/pages/{page['id']}",
        json={
            "name": "活动页二版",
            "slug": "campaign-home-v2",
            "terminal_type": "mobile",
            "page_schema": build_schema("草稿二版"),
            "navigation": build_navigation("活动", "#ee0a24"),
        },
        headers=headers,
    )
    assert save_draft_resp.status_code == 200

    published_after_draft = client.get("/api/pages/published/by-slug/campaign-home")
    assert published_after_draft.status_code == 200
    published_after_draft_body = published_after_draft.json()
    assert published_after_draft_body["slug"] == "campaign-home"
    assert published_after_draft_body["schema"]["children"][0]["props"]["text"] == "线上初版"
    assert published_after_draft_body["navigation"]["tabs"][0]["label"] == "首页"
    assert published_after_draft_body["version"] == original_version

    old_navigation_resp = client.get(f"/api/pages/{page['id']}/navigation/published")
    assert old_navigation_resp.status_code == 200
    assert old_navigation_resp.json()["tabs"][0]["label"] == "首页"

    new_slug_before_publish = client.get("/api/pages/published/by-slug/campaign-home-v2")
    assert new_slug_before_publish.status_code == 404

    republish_resp = client.post(f"/api/pages/{page['id']}/publish", headers=headers)
    assert republish_resp.status_code == 200

    old_slug_after_publish = client.get("/api/pages/published/by-slug/campaign-home")
    assert old_slug_after_publish.status_code == 404

    new_slug_after_publish = client.get("/api/pages/published/by-slug/campaign-home-v2")
    assert new_slug_after_publish.status_code == 200
    new_slug_after_publish_body = new_slug_after_publish.json()
    assert new_slug_after_publish_body["slug"] == "campaign-home-v2"
    assert new_slug_after_publish_body["schema"]["children"][0]["props"]["text"] == "草稿二版"
    assert new_slug_after_publish_body["navigation"]["tabs"][0]["label"] == "活动"
    assert new_slug_after_publish_body["version"] != original_version
