from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.models.entities import Product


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


def create_category(
    client: TestClient,
    headers: dict[str, str],
    *,
    name: str,
    code: str,
    parent_id: int | None = None,
    sort_order: int = 0,
) -> dict:
    response = client.post(
        "/api/product-categories",
        json={
            "name": name,
            "code": code,
            "parent_id": parent_id,
            "sort_order": sort_order,
        },
        headers=headers,
    )
    assert response.status_code == 200
    return response.json()


def create_product(client: TestClient, headers: dict[str, str], category_id: int) -> dict:
    response = client.post(
        "/api/products",
        json={
            "category_id": category_id,
            "name": "分类测试商品",
            "slug": f"category-product-{category_id}",
            "price": "99.00",
            "stock": 10,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert response.status_code == 200
    return response.json()


def test_category_tree_crud_and_public_listing(client: TestClient) -> None:
    headers = auth_headers(
        client,
        username="category-admin",
        email="category-admin@example.com",
        phone="13800000991",
    )
    root = create_category(client, headers, name="手机数码", code="electronics", sort_order=1)
    child = create_category(
        client,
        headers,
        name="手机配件",
        code="mobile-accessories",
        parent_id=root["id"],
        sort_order=2,
    )

    list_resp = client.get("/api/product-categories", headers=headers)
    assert list_resp.status_code == 200
    category_items = list_resp.json()
    assert {"electronics", "mobile-accessories"}.issubset({item["code"] for item in category_items})

    tree_resp = client.get("/api/product-categories/tree", headers=headers)
    assert tree_resp.status_code == 200
    tree = tree_resp.json()
    root_node = next(item for item in tree if item["code"] == "electronics")
    assert any(child_item["code"] == "mobile-accessories" for child_item in root_node["children"])

    update_resp = client.put(
        f"/api/product-categories/{child['id']}",
        json={"description": "适配壳膜充电器", "sort_order": 3},
        headers=headers,
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["description"] == "适配壳膜充电器"
    assert update_resp.json()["sort_order"] == 3

    public_tree_resp = client.get("/api/categories/tree")
    assert public_tree_resp.status_code == 200
    assert public_tree_resp.json()[0]["children"][0]["code"] == "mobile-accessories"


def test_category_delete_conflict_for_children_and_products(client: TestClient) -> None:
    headers = auth_headers(
        client,
        username="category-admin-2",
        email="category-admin-2@example.com",
        phone="13800000992",
    )
    root = create_category(client, headers, name="服饰测试", code="fashion-test")
    child = create_category(client, headers, name="男装测试", code="menswear-test", parent_id=root["id"])

    delete_root_resp = client.delete(f"/api/product-categories/{root['id']}", headers=headers)
    assert delete_root_resp.status_code == 409
    assert delete_root_resp.json()["detail"] == "Category has child categories"

    create_product(client, headers, child["id"])
    delete_child_resp = client.delete(f"/api/product-categories/{child['id']}", headers=headers)
    assert delete_child_resp.status_code == 409
    assert delete_child_resp.json()["detail"] == "Category is referenced by products"


def test_category_permission_required_for_crud(client: TestClient) -> None:
    admin_headers = auth_headers(
        client,
        username="category-admin-3",
        email="category-admin-3@example.com",
        phone="13800000993",
    )
    category = create_category(client, admin_headers, name="食品", code="food")
    user_headers = auth_headers(
        client,
        username="category-user",
        email="category-user@example.com",
        phone="13800000994",
    )

    list_resp = client.get("/api/product-categories", headers=user_headers)
    assert list_resp.status_code == 403
    assert "product_category:read" in list_resp.json()["detail"]

    create_resp = client.post(
        "/api/product-categories",
        json={"name": "零食", "code": "snacks"},
        headers=user_headers,
    )
    assert create_resp.status_code == 403
    assert "product_category:create" in create_resp.json()["detail"]

    delete_resp = client.delete(f"/api/product-categories/{category['id']}", headers=user_headers)
    assert delete_resp.status_code == 403
    assert "product_category:delete" in delete_resp.json()["detail"]


def test_category_validation_for_duplicates_cycles_and_missing_parent(client: TestClient) -> None:
    headers = auth_headers(
        client,
        username="category-admin-4",
        email="category-admin-4@example.com",
        phone="13800000995",
    )
    root = create_category(client, headers, name="家居测试", code="home-test")
    child = create_category(client, headers, name="家纺测试", code="home-textile-test", parent_id=root["id"])

    duplicate_resp = client.post(
        "/api/product-categories",
        json={"name": "家居测试", "code": "home-test-2"},
        headers=headers,
    )
    assert duplicate_resp.status_code == 409

    missing_parent_resp = client.post(
        "/api/product-categories",
        json={"name": "厨房", "code": "kitchen", "parent_id": 9999},
        headers=headers,
    )
    assert missing_parent_resp.status_code == 404
    assert missing_parent_resp.json()["detail"] == "Category not found"

    cycle_resp = client.put(
        f"/api/product-categories/{root['id']}",
        json={"parent_id": child["id"]},
        headers=headers,
    )
    assert cycle_resp.status_code == 400
    assert cycle_resp.json()["detail"] == "Category parent would create a cycle"


def test_public_categories_support_ids_and_product_count(client: TestClient) -> None:
    headers = auth_headers(
        client,
        username="category-admin-5",
        email="category-admin-5@example.com",
        phone="13800000996",
    )
    root = create_category(client, headers, name="美妆", code="beauty")
    child = create_category(client, headers, name="护肤", code="skincare", parent_id=root["id"])
    other = create_category(client, headers, name="家清", code="cleaning")

    child_product_resp = client.post(
        "/api/products",
        json={
            "category_id": child["id"],
            "name": "护肤测试商品",
            "slug": "skincare-product",
            "price": "79.00",
            "stock": 10,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert child_product_resp.status_code == 200

    other_product_resp = client.post(
        "/api/products",
        json={
            "category_id": other["id"],
            "name": "家清测试商品",
            "slug": "cleaning-product",
            "price": "39.00",
            "stock": 10,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert other_product_resp.status_code == 200

    list_resp = client.get(f"/api/categories?ids={root['id']},{child['id']}&include_product_count=true")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert {item["id"] for item in items} == {root["id"], child["id"]}
    counts = {item["id"]: item["product_count"] for item in items}
    assert counts[root["id"]] in {0, None}
    assert counts[child["id"]] == 1

    tree_resp = client.get("/api/categories/tree?include_product_count=true")
    assert tree_resp.status_code == 200
    tree = tree_resp.json()
    beauty_node = next(item for item in tree if item["id"] == root["id"])
    skincare_node = next(item for item in beauty_node["children"] if item["id"] == child["id"])
    assert skincare_node["product_count"] == 1


def test_public_products_support_ids_recommend_and_sort(client: TestClient) -> None:
    headers = auth_headers(
        client,
        username="category-admin-6",
        email="category-admin-6@example.com",
        phone="13800000997",
    )
    category = create_category(client, headers, name="鞋包", code="bags")

    product_a_resp = client.post(
        "/api/products",
        json={
            "category_id": category["id"],
            "name": "高销量背包",
            "slug": "bags-product-a",
            "price": "99.00",
            "stock": 10,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert product_a_resp.status_code == 200
    product_a = product_a_resp.json()

    product_b_resp = client.post(
        "/api/products",
        json={
            "category_id": category["id"],
            "name": "高价旅行箱",
            "slug": "bags-product-b",
            "price": "199.00",
            "stock": 10,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert product_b_resp.status_code == 200
    product_b = product_b_resp.json()

    session_factory = app.state.testing_session_factory
    with session_factory() as db:
        first = db.get(Product, product_a["id"])
        second = db.get(Product, product_b["id"])
        assert first is not None
        assert second is not None
        first.sales_count = 30
        second.sales_count = 5
        db.commit()

    sorted_by_price_resp = client.get(f"/api/products?ids={product_a['id']},{product_b['id']}&sort=price_desc")
    assert sorted_by_price_resp.status_code == 200
    sorted_items = sorted_by_price_resp.json()["items"]
    assert [item["id"] for item in sorted_items] == [product_b["id"], product_a["id"]]

    recommend_resp = client.get(f"/api/products?ids={product_a['id']},{product_b['id']}&recommend=true")
    assert recommend_resp.status_code == 200
    recommend_items = recommend_resp.json()["items"]
    assert [item["id"] for item in recommend_items] == [product_a["id"], product_b["id"]]
