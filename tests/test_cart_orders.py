from __future__ import annotations

from contextlib import contextmanager

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import CartItem, CartItemStatus, Customer, FavoriteItem, Order, Product, UserCoupon
from app.repositories.cart_orders import list_cart_order_summaries
from app.services.cart_orders import CheckoutCartOrderInput, batch_checkout_customer_carts


def admin_headers(client: TestClient) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": "cart-admin",
            "email": "cart-admin@example.com",
            "phone": "13800000999",
            "password": "Admin12345",
        },
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": "cart-admin", "password": "Admin12345"})
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def member_headers(
    client: TestClient,
    *,
    username: str,
    email: str,
    phone: str,
) -> dict[str, str]:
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
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def create_product(client: TestClient, headers: dict[str, str], *, slug: str, price: str = "99.00", stock: int = 20) -> dict:
    category_resp = client.post(
        "/api/product-categories",
        json={"name": f"{slug}-分类", "code": f"{slug}-cat"},
        headers=headers,
    )
    assert category_resp.status_code == 200
    category = category_resp.json()
    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category["id"],
            "name": f"{slug}-商品",
            "slug": slug,
            "price": price,
            "stock": stock,
            "images": [],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    return product_resp.json()


def create_default_address(client: TestClient, headers: dict[str, str], *, phone: str) -> None:
    resp = client.post(
        "/api/user/address",
        json={
            "contact": "张三",
            "phone": phone,
            "province": "浙江省",
            "city": "杭州市",
            "district": "西湖区",
            "detail": "文三路 100 号",
            "is_default": True,
        },
        headers=headers,
    )
    assert resp.status_code == 200


def add_cart_item(client: TestClient, headers: dict[str, str], product: dict, *, quantity: int = 1) -> dict:
    resp = client.post(
        "/api/cart/items",
        json={"product_id": product["id"], "sku_id": product["skus"][0]["id"], "quantity": quantity},
        headers=headers,
    )
    assert resp.status_code == 200
    return resp.json()


@contextmanager
def get_db(client: TestClient):
    session_factory = client.app.state.testing_session_factory
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


def get_customer_by_email(db: Session, email: str) -> Customer:
    customer = db.scalar(select(Customer).where(Customer.email == email))
    assert customer is not None
    return customer


def test_cart_orders_repository_filters_active_carts(client: TestClient) -> None:
    admin = admin_headers(client)
    product = create_product(client, admin, slug="cart-filter-product")

    alice_headers = member_headers(client, username="alice", email="alice@example.com", phone="13800000021")
    bob_headers = member_headers(client, username="bob", email="bob@example.com", phone="13800000022")
    add_cart_item(client, alice_headers, product, quantity=1)
    add_cart_item(client, bob_headers, product, quantity=2)

    with get_db(client) as db:
        bob_customer = get_customer_by_email(db, "bob@example.com")
        total, rows = list_cart_order_summaries(db, keyword="cart-filter", page=1, page_size=10)
        assert total == 2
        assert rows[0].customer_id == bob_customer.id

        alice_customer = get_customer_by_email(db, "alice@example.com")
        alice_item = db.scalar(select(CartItem).where(CartItem.customer_id == alice_customer.id))
        assert alice_item is not None
        alice_item.status = CartItemStatus.checked_out
        db.commit()

        filtered_total, filtered_rows = list_cart_order_summaries(
            db,
            customer_id=bob_customer.id,
            keyword="cart-filter",
            page=1,
            page_size=10,
        )
        assert filtered_total == 1
        assert filtered_rows[0].customer_id == bob_customer.id


def test_cart_orders_service_marks_items_checked_out(client: TestClient) -> None:
    admin = admin_headers(client)
    product = create_product(client, admin, slug="cart-service-product", stock=8)
    member = member_headers(client, username="service-user", email="service@example.com", phone="13800000031")
    create_default_address(client, member, phone="13800000031")
    add_cart_item(client, member, product, quantity=2)

    with get_db(client) as db:
        customer = get_customer_by_email(db, "service@example.com")
        results = batch_checkout_customer_carts(
            db,
            [CheckoutCartOrderInput(customer_id=customer.id, manager_id=1)],
        )
        assert len(results) == 1
        order = db.scalar(select(Order).where(Order.id == results[0].order_id))
        assert order is not None
        assert order.status.value == "pending"
        items = db.scalars(select(CartItem).where(CartItem.customer_id == customer.id)).all()
        assert items
        assert all(item.status == CartItemStatus.checked_out for item in items)
        assert all(item.checkout_order_id == order.id for item in items)


def test_cart_orders_api_masks_user_snapshot(client: TestClient) -> None:
    admin = admin_headers(client)
    product = create_product(client, admin, slug="cart-api-product")
    member = member_headers(client, username="snapshot-user", email="snapshot@example.com", phone="13800000041")
    add_cart_item(client, member, product, quantity=1)

    resp = client.get("/api/cart-orders?page=1&page_size=10&keyword=cart-api", headers=admin)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["user"]["phone"] == "138****0041"
    assert body["items"][0]["user"]["email"] == "sn***@example.com"
    assert body["items"][0]["items"][0]["specs"] == []


def test_cart_orders_api_validates_paging_and_negative_quantity(client: TestClient) -> None:
    admin = admin_headers(client)
    paging_resp = client.get("/api/cart-orders?page=0&page_size=10", headers=admin)
    assert paging_resp.status_code == 422

    product = create_product(client, admin, slug="cart-negative-product")
    member = member_headers(client, username="negative-user", email="negative@example.com", phone="13800000051")
    negative_resp = client.post(
        "/api/cart/items",
        json={"product_id": product["id"], "sku_id": product["skus"][0]["id"], "quantity": -1},
        headers=member,
    )
    assert negative_resp.status_code == 422


def test_batch_checkout_preserves_coupon_pricing_and_stock(client: TestClient) -> None:
    admin = admin_headers(client)
    product = create_product(client, admin, slug="cart-checkout-product", stock=12)
    member = member_headers(client, username="checkout-user", email="checkout@example.com", phone="13800000061")
    create_default_address(client, member, phone="13800000061")
    add_cart_item(client, member, product, quantity=2)

    with get_db(client) as db:
        customer = get_customer_by_email(db, "checkout@example.com")
        customer_id = customer.id

    template_resp = client.post(
        "/api/marketing/coupon-templates",
        json={
            "name": "购物车满减券",
            "type": "discount",
            "value": "20.00",
            "min_order_amount": "100.00",
            "valid_days": 7,
            "total_quantity": 10,
            "per_user_limit": 1,
            "goods_scope": "all",
            "scope_detail": None,
            "description": "满100减20",
            "enabled": True,
        },
        headers=admin,
    )
    assert template_resp.status_code == 201
    template = template_resp.json()

    issue_resp = client.post(
        f"/api/marketing/coupon-templates/{template['id']}/issue",
        json={"customer_ids": [customer_id], "quantity_per_user": 1},
        headers=admin,
    )
    assert issue_resp.status_code == 200

    coupons_resp = client.get(f"/api/marketing/customers/{customer_id}/coupons", headers=admin)
    assert coupons_resp.status_code == 200
    user_coupon = coupons_resp.json()[0]

    checkout_resp = client.post(
        "/api/cart-orders/batch-checkout",
        json={"items": [{"customer_id": customer_id, "user_coupon_id": user_coupon["id"]}]},
        headers=admin,
    )
    assert checkout_resp.status_code == 200
    order_id = checkout_resp.json()["items"][0]["order_id"]

    order_resp = client.get(f"/api/orders/{order_id}", headers=admin)
    assert order_resp.status_code == 200
    order = order_resp.json()
    assert order["status"] == "pending"
    assert order["total_amount"] == "198.00"
    assert order["discount_amount"] == "20.00"
    assert order["payable_amount"] == "178.00"

    with get_db(client) as db:
        cart_items = db.scalars(select(CartItem).where(CartItem.customer_id == customer_id)).all()
        assert cart_items
        assert all(item.status == CartItemStatus.checked_out for item in cart_items)
        product_in_db = db.get(Product, product["id"])
        assert product_in_db is not None
        assert product_in_db.stock == 10
        coupon_in_db = db.get(UserCoupon, user_coupon["id"])
        assert coupon_in_db is not None
        assert coupon_in_db.status.value == "used"

    second_checkout_resp = client.post(
        "/api/cart-orders/batch-checkout",
        json={"items": [{"customer_id": customer_id}]},
        headers=admin,
    )
    assert second_checkout_resp.status_code == 400


def test_batch_move_to_favorites_is_deduplicated_and_clears_cart(client: TestClient) -> None:
    admin = admin_headers(client)
    product = create_product(client, admin, slug="cart-favorite-product", stock=12)
    member = member_headers(client, username="favorite-user", email="favorite@example.com", phone="13800000071")
    add_cart_item(client, member, product, quantity=1)

    with get_db(client) as db:
        customer = get_customer_by_email(db, "favorite@example.com")
        customer_id = customer.id
        db.add(FavoriteItem(customer_id=customer_id, product_id=product["id"], sku_id=product["skus"][0]["id"]))
        db.commit()

    second_product = create_product(client, admin, slug="cart-favorite-product-2", stock=12)
    add_cart_item(client, member, second_product, quantity=1)

    move_resp = client.post(
        "/api/cart-orders/batch-move-to-favorites",
        json={"customer_ids": [customer_id]},
        headers=admin,
    )
    assert move_resp.status_code == 200
    body = move_resp.json()
    assert body["items"][0]["customer_id"] == customer_id
    assert body["items"][0]["moved_count"] == 1
    assert body["items"][0]["skipped_existing_count"] == 1

    favorites_resp = client.get(f"/api/customers/{customer_id}/favorites", headers=admin)
    assert favorites_resp.status_code == 200
    favorites = favorites_resp.json()
    assert len(favorites) == 2
    assert {item["product_id"] for item in favorites} == {product["id"], second_product["id"]}

    cart_orders_resp = client.get(f"/api/cart-orders?customer_id={customer_id}&page=1&page_size=10", headers=admin)
    assert cart_orders_resp.status_code == 200
    assert cart_orders_resp.json()["total"] == 0

    with get_db(client) as db:
        assert db.scalars(select(CartItem).where(CartItem.customer_id == customer_id)).all() == []


def test_storefront_favorites_crud(client: TestClient) -> None:
    admin = admin_headers(client)
    product = create_product(client, admin, slug="storefront-favorite-product", stock=10)
    member = member_headers(client, username="storefront-fav", email="storefront-fav@example.com", phone="13800000081")

    create_resp = client.post(
        "/api/store/favorites",
        json={"product_id": product["id"], "sku_id": product["skus"][0]["id"]},
        headers=member,
    )
    assert create_resp.status_code == 200
    favorite = create_resp.json()
    assert favorite["product_id"] == product["id"]
    assert favorite["sku_id"] == product["skus"][0]["id"]

    list_resp = client.get("/api/store/favorites", headers=member)
    assert list_resp.status_code == 200
    favorites = list_resp.json()
    assert len(favorites) == 1
    assert favorites[0]["id"] == favorite["id"]

    delete_resp = client.delete(f"/api/store/favorites/{favorite['id']}", headers=member)
    assert delete_resp.status_code == 200

    empty_resp = client.get("/api/store/favorites", headers=member)
    assert empty_resp.status_code == 200
    assert empty_resp.json() == []
