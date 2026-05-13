from __future__ import annotations

import os
import time
from dataclasses import dataclass

import httpx

BASE_URL = os.getenv("SMOKE_API_BASE_URL", "http://localhost:8000/api").rstrip("/")
ADMIN_USERNAME = os.getenv("SMOKE_ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("SMOKE_ADMIN_PASSWORD", "Admin@123456")
USER_PASSWORD = os.getenv("SMOKE_USER_PASSWORD", "Smoke@123456")


@dataclass
class SessionBundle:
    client: httpx.Client
    access_token: str

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access_token}"}


def raise_for_error(response: httpx.Response) -> None:
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text
        raise RuntimeError(f"{exc.request.method} {exc.request.url} failed: {exc.response.status_code} {detail}") from exc


def login(client: httpx.Client, username: str, password: str) -> SessionBundle:
    response = client.post(
        f"{BASE_URL}/auth/login",
        json={"username": username, "password": password},
    )
    raise_for_error(response)
    return SessionBundle(client=client, access_token=response.json()["access_token"])


def register_or_login_user(client: httpx.Client) -> SessionBundle:
    suffix = int(time.time())
    username = f"points-smoke-{suffix}"
    email = f"{username}@example.com"
    response = client.post(
        f"{BASE_URL}/auth/register",
        json={"username": username, "email": email, "phone": f"138{suffix % 100000000:08d}", "password": USER_PASSWORD},
    )
    if response.status_code not in (200, 201):
        raise_for_error(response)
    return login(client, username, USER_PASSWORD)


def ensure_default_address(user: SessionBundle) -> int:
    response = user.client.get(f"{BASE_URL}/user/address/default", headers=user.headers)
    raise_for_error(response)
    payload = response.json()
    address = payload.get("data")
    if address:
        return int(address["id"])
    regions_response = user.client.get(f"{BASE_URL}/regions")
    raise_for_error(regions_response)
    regions = regions_response.json()
    province = next((item for item in regions if str(item.get("code")) == "310000"), regions[0])
    city = (province.get("children") or [None])[0]
    district = (city.get("children") or [None])[0] if city else None
    if not province or not city or not district:
        raise RuntimeError("Failed to resolve a valid region path for smoke test address")
    create_response = user.client.post(
        f"{BASE_URL}/user/address",
        headers=user.headers,
        json={
            "contact": "积分测试用户",
            "phone": "13800000000",
            "province_code": province["code"],
            "city_code": city["code"],
            "district_code": district["code"],
            "province": province["name"],
            "city": city["name"],
            "district": district["name"],
            "detail": "世纪大道 100 号",
            "is_default": True,
        },
    )
    raise_for_error(create_response)
    return int(create_response.json()["data"]["id"])


def main() -> None:
    with httpx.Client(timeout=30.0) as client:
        admin = login(client, ADMIN_USERNAME, ADMIN_PASSWORD)
        user = register_or_login_user(client)

        settings_response = admin.client.put(
            f"{BASE_URL}/settings/points-exchange",
            headers=admin.headers,
            json={
                "enabled": True,
                "rules_text": "积分兑换冒烟测试文案：下单后扣减积分与库存，后台可继续发货流转。",
            },
        )
        raise_for_error(settings_response)

        products_response = admin.client.get(
            f"{BASE_URL}/products",
            headers=admin.headers,
            params={"status": "active", "page": 1, "page_size": 20},
        )
        raise_for_error(products_response)
        products = products_response.json()["items"]
        product = next((item for item in products if int(item.get("stock") or 0) > 0), None)
        if product is None:
            raise RuntimeError("No active product with stock found for points exchange smoke test")

        product_detail_response = admin.client.get(
            f"{BASE_URL}/products/{product['id']}",
            headers=admin.headers,
        )
        raise_for_error(product_detail_response)
        product_detail = product_detail_response.json()
        sku = next((item for item in product_detail.get("skus", []) if int(item.get("stock") or 0) > 0), None)
        if sku is None:
            raise RuntimeError("Selected product has no SKU with stock")

        patch_response = admin.client.patch(
            f"{BASE_URL}/products/{product['id']}",
            headers=admin.headers,
            json={
                "is_points_exchange_enabled": True,
                "points_exchange_price_type": "points",
                "points_exchange_points": 20,
                "points_exchange_cash_amount": 0,
                "points_exchange_stock": 5,
                "points_exchange_user_limit": 5,
                "points_exchange_daily_limit": 2,
                "points_exchange_weekly_limit": 5,
                "points_exchange_sort_order": 1,
                "points_exchange_description": "积分兑换冒烟测试商品说明",
                "points_exchange_recommend": True,
                "status": "active",
            },
        )
        raise_for_error(patch_response)

        profile_response = user.client.get(f"{BASE_URL}/store/me", headers=user.headers)
        raise_for_error(profile_response)
        customer_id = int(profile_response.json()["customer_id"])

        adjust_response = admin.client.post(
            f"{BASE_URL}/customers/{customer_id}/points/adjust",
            headers=admin.headers,
            json={"points_change": 200, "description": "积分兑换冒烟测试充值"},
        )
        raise_for_error(adjust_response)
        updated_profile_response = user.client.get(f"{BASE_URL}/store/me", headers=user.headers)
        raise_for_error(updated_profile_response)
        updated_profile = updated_profile_response.json()
        if int(updated_profile.get("points") or 0) < 20:
            records_response = admin.client.get(
                f"{BASE_URL}/customers/{customer_id}/points/records",
                headers=admin.headers,
                params={"page": 1, "page_size": 10},
            )
            raise_for_error(records_response)
            raise RuntimeError(
                f"Customer points did not update as expected. profile_points={updated_profile.get('points')} records={records_response.text}"
            )

        address_id = ensure_default_address(user)

        store_products_response = user.client.get(
            f"{BASE_URL}/store/points-exchange/products",
            params={"page": 1, "page_size": 20, "sort": "recommended"},
        )
        raise_for_error(store_products_response)
        exchange_product = next((item for item in store_products_response.json()["items"] if int(item["id"]) == int(product["id"])), None)
        if exchange_product is None:
            raise RuntimeError("Configured product is not visible in storefront points exchange list")

        detail_response = user.client.get(f"{BASE_URL}/store/points-exchange/products/{product['id']}")
        raise_for_error(detail_response)
        visit_response = user.client.post(f"{BASE_URL}/store/points-exchange/products/{product['id']}/visit", headers=user.headers)
        raise_for_error(visit_response)

        order_response = user.client.post(
            f"{BASE_URL}/store/points-exchange/orders",
            headers={**user.headers, "X-Idempotency-Key": f"smoke-{int(time.time())}-{product['id']}"},
            json={
                "product_id": product["id"],
                "sku_id": sku["id"],
                "quantity": 1,
                "address_id": address_id,
                "remark": "积分兑换冒烟测试订单",
            },
        )
        raise_for_error(order_response)
        order = order_response.json()
        order_id = int(order["id"])

        store_order_list_response = user.client.get(
            f"{BASE_URL}/store/orders",
            headers=user.headers,
            params={"business_type": "points_exchange", "page": 1, "page_size": 20},
        )
        raise_for_error(store_order_list_response)
        if not any(int(item["id"]) == order_id for item in store_order_list_response.json()["items"]):
            raise RuntimeError("Points exchange order is not visible in storefront order list")

        admin_detail_update = admin.client.put(
            f"{BASE_URL}/orders/{order_id}/exchange-detail",
            headers=admin.headers,
            json={"remark": "管理员已接单", "delivery_contact": "积分测试用户"},
        )
        raise_for_error(admin_detail_update)

        for next_status in ("paid", "shipped", "completed"):
            status_response = admin.client.post(
                f"{BASE_URL}/orders/{order_id}/exchange-status",
                headers=admin.headers,
                json={"status": next_status},
            )
            raise_for_error(status_response)

        final_order_response = admin.client.get(f"{BASE_URL}/orders/{order_id}", headers=admin.headers)
        raise_for_error(final_order_response)
        final_order = final_order_response.json()

        dashboard_response = admin.client.get(f"{BASE_URL}/points-exchange/dashboard", headers=admin.headers)
        raise_for_error(dashboard_response)
        dashboard = dashboard_response.json()

        print("SMOKE_TEST_OK")
        print("product_id", product["id"])
        print("customer_id", customer_id)
        print("order_id", order_id)
        print("final_status", final_order["status"])
        print("points_used", final_order.get("points_amount"))
        print("dashboard_order_count", dashboard.get("exchange_order_count"))
        print("dashboard_conversion_rate", dashboard.get("exchange_conversion_rate"))


if __name__ == "__main__":
    main()
