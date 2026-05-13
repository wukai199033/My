from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.v1 import products, uploads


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


def test_product_image_upload_reservation_uses_filesystem_public_url(client: TestClient) -> None:
    headers = auth_headers(client)

    uploads_resp = client.post("/api/uploads/product-image", headers=headers)
    assert uploads_resp.status_code == 200
    uploads_body = uploads_resp.json()
    assert uploads_body["object_key"].startswith("products/")
    assert uploads_body["upload_url"].startswith("/api/uploads/product-image/products/")
    assert uploads_body["upload_url"].endswith("?presigned=true")
    assert uploads_body["public_url"].startswith("/uploads/products/")

    put_resp = client.put(
        uploads_body["upload_url"],
        content=b"fake-image-bytes",
        headers={"Content-Type": "image/png"},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["public_url"] == uploads_body["public_url"]

    get_resp = client.get(uploads_body["public_url"])
    assert get_resp.status_code == 200
    assert get_resp.content == b"fake-image-bytes"
    assert get_resp.headers["content-type"].startswith("image/png")

    legacy_resp = client.post("/api/products/uploads/product-image", headers=headers)
    assert legacy_resp.status_code == 200
    legacy_body = legacy_resp.json()
    assert legacy_body["object_key"].startswith("products/")
    assert legacy_body["upload_url"].startswith("/api/uploads/product-image/products/")
    assert legacy_body["upload_url"].endswith("?presigned=true")
    assert legacy_body["public_url"].startswith("/uploads/products/")


def test_product_image_upload_reservation_uses_minio_presigned_url(client: TestClient, monkeypatch) -> None:
    headers = auth_headers(client)

    monkeypatch.setattr(uploads, "get_object_storage_driver", lambda: "minio")
    monkeypatch.setattr(
        uploads,
        "build_presigned_put_url",
        lambda object_key, expires_seconds=None: f"http://localhost:9010/uploads/{object_key}?X-Amz-Signature=fake",
    )
    monkeypatch.setattr(uploads, "build_public_url", lambda object_key: f"/uploads/{object_key}")

    uploads_resp = client.post("/api/uploads/product-image", headers=headers)
    assert uploads_resp.status_code == 200
    uploads_body = uploads_resp.json()
    assert uploads_body["upload_url"].startswith("http://localhost:9010/uploads/products/")
    assert "X-Amz-Signature" in uploads_body["upload_url"]
    assert uploads_body["public_url"].startswith("/uploads/products/")

    legacy_resp = client.post("/api/products/uploads/product-image", headers=headers)
    assert legacy_resp.status_code == 200
    legacy_body = legacy_resp.json()
    assert legacy_body["upload_url"].startswith("http://localhost:9010/uploads/products/")
    assert "X-Amz-Signature" in legacy_body["upload_url"]
    assert legacy_body["public_url"].startswith("/uploads/products/")


def test_product_media_urls_are_normalized_to_upload_proxy(client: TestClient) -> None:
    headers = auth_headers(client)

    category_resp = client.post(
        "/api/product-categories",
        json={"name": "媒体分类", "code": "media-cat"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category = category_resp.json()

    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category["id"],
            "name": "媒体商品",
            "slug": "media-product",
            "price": "19.90",
            "stock": 5,
            "cover_image": "http://localhost:9010/uploads/products/demo-cover.png",
            "images": ["http://localhost:9010/uploads/products/demo-gallery.png"],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    body = product_resp.json()
    assert body["cover_image"] == "/uploads/products/demo-cover.png"
    assert body["images"] == ["/uploads/products/demo-gallery.png"]
    assert body["skus"][0]["image"] == "/uploads/products/demo-cover.png"

    detail_resp = client.get(f"/api/products/{body['id']}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["cover_image"] == "/uploads/products/demo-cover.png"
    assert detail["images"] == ["/uploads/products/demo-gallery.png"]
    assert detail["skus"][0]["image"] == "/uploads/products/demo-cover.png"
