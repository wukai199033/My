from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models.entities import UserAddress


def auth_headers(client: TestClient, *, username: str = "member", email: str = "member@example.com", phone: str = "13800000011") -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "phone": phone,
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": username, "password": "Admin12345"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def create_product(client: TestClient, headers: dict[str, str]) -> dict:
    category_resp = client.post("/api/product-categories", json={"name": "用户中心分类", "code": "user-center-cat"}, headers=headers)
    assert category_resp.status_code == 200
    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category_resp.json()["id"],
            "name": "用户中心商品",
            "slug": "user-center-product",
            "price": "99.00",
            "stock": 10,
            "cover_image": "/uploads/products/demo-cover.png",
            "images": ["/uploads/products/demo-cover.png"],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    return product_resp.json()


def test_profile_update_success(client: TestClient) -> None:
    headers = auth_headers(client)
    resp = client.patch("/api/user/profile", json={"username": "新昵称", "phone": "13800000012"}, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["username"] == "新昵称"
    assert body["data"]["phone"] == "13800000012"


def test_profile_update_rejects_sensitive_word(client: TestClient) -> None:
    headers = auth_headers(client)
    resp = client.patch("/api/user/profile", json={"username": "官方账号"}, headers=headers)
    assert resp.status_code == 400
    assert "blocked" in resp.json()["detail"]


def test_profile_update_rejects_duplicate_phone(client: TestClient) -> None:
    auth_headers(client, username="another", email="another@example.com", phone="13800000013")
    headers = auth_headers(client)
    resp = client.patch("/api/user/profile", json={"phone": "13800000013"}, headers=headers)
    assert resp.status_code == 409


def test_address_create_and_fetch_default(client: TestClient) -> None:
    headers = auth_headers(client)
    create_resp = client.post(
        "/api/user/address",
        json={
            "contact": "张三",
            "phone": "13800000011",
            "province": "浙江省",
            "city": "杭州市",
            "district": "西湖区",
            "detail": "文三路 100 号",
            "is_default": True,
        },
        headers=headers,
    )
    assert create_resp.status_code == 200
    default_resp = client.get("/api/user/address/default", headers=headers)
    assert default_resp.status_code == 200
    assert default_resp.json()["data"]["contact"] == "张三"


def test_address_update_can_switch_default(client: TestClient) -> None:
    headers = auth_headers(client)
    first = client.post(
        "/api/user/address",
        json={"contact": "甲甲", "phone": "13800000011", "province": "浙", "city": "杭", "district": "西湖", "detail": "古墩路 18 号", "is_default": True},
        headers=headers,
    ).json()["data"]
    second = client.post(
        "/api/user/address",
        json={"contact": "乙乙", "phone": "13800000011", "province": "浙", "city": "杭", "district": "拱墅", "detail": "湖州街 66 号", "is_default": False},
        headers=headers,
    ).json()["data"]
    resp = client.post(f"/api/user/address/{second['id']}/default", headers=headers)
    assert resp.status_code == 200
    refreshed = client.get("/api/user/address/default", headers=headers).json()["data"]
    assert refreshed["id"] == second["id"]
    assert refreshed["id"] != first["id"]


def test_address_delete_reassigns_default(client: TestClient) -> None:
    headers = auth_headers(client)
    first = client.post(
        "/api/user/address",
        json={"contact": "甲甲", "phone": "13800000011", "province": "浙", "city": "杭", "district": "西湖", "detail": "学院路 18 号", "is_default": True},
        headers=headers,
    ).json()["data"]
    second = client.post(
        "/api/user/address",
        json={"contact": "乙乙", "phone": "13800000011", "province": "浙", "city": "杭", "district": "上城", "detail": "庆春路 88 号", "is_default": False},
        headers=headers,
    ).json()["data"]
    delete_resp = client.delete(f"/api/user/address/{first['id']}", headers=headers)
    assert delete_resp.status_code == 200
    assert len(delete_resp.json()["data"]) == 1
    default_resp = client.get("/api/user/address/default", headers=headers)
    assert default_resp.json()["data"]["id"] == second["id"]


def test_create_order_requires_default_address(client: TestClient) -> None:
    headers = auth_headers(client)
    product = create_product(client, headers)
    resp = client.post(
        "/api/store/orders",
        json={"items": [{"product_id": product["id"], "sku_id": product["skus"][0]["id"], "quantity": 1}]},
        headers=headers,
    )
    assert resp.status_code == 400
    assert "default shipping address" in resp.json()["detail"]


def test_create_order_rejects_incomplete_default_address(client: TestClient) -> None:
    headers = auth_headers(client)
    product = create_product(client, headers)
    create_resp = client.post(
        "/api/user/address",
        json={"contact": "收货人", "phone": "13800000011", "province": "浙", "city": "杭", "district": "西湖", "detail": "完整地址 66 号", "is_default": True},
        headers=headers,
    )
    address_id = create_resp.json()["data"]["id"]
    session_factory = client.app.state.testing_session_factory
    with session_factory() as db:
        address = db.scalar(select(UserAddress).where(UserAddress.id == address_id))
        assert address is not None
        address.district = ""
        db.commit()
    resp = client.post(
        "/api/store/orders",
        json={"items": [{"product_id": product["id"], "sku_id": product["skus"][0]["id"], "quantity": 1}]},
        headers=headers,
    )
    assert resp.status_code == 400
    assert "incomplete" in resp.json()["detail"]


def test_create_order_uses_default_address_snapshot(client: TestClient) -> None:
    headers = auth_headers(client)
    product = create_product(client, headers)
    client.post(
        "/api/user/address",
        json={"contact": "李四", "phone": "13800000011", "province": "浙江省", "city": "杭州市", "district": "滨江区", "detail": "网商路 699 号", "is_default": True},
        headers=headers,
    )
    resp = client.post(
        "/api/store/orders",
        json={"items": [{"product_id": product["id"], "sku_id": product["skus"][0]["id"], "quantity": 1}]},
        headers=headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["delivery_contact"] == "李四"
    assert body["delivery_phone"] == "13800000011"
    assert body["delivery_city"] == "杭州市"
