from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models.entities import Customer, PointsRecord


def register_and_login(client: TestClient, *, username: str, email: str, phone: str, password: str) -> dict[str, str]:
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
    login_resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_admin_adjust_points_persists_customer_balance_and_record(client: TestClient) -> None:
    admin_headers = register_and_login(
        client,
        username="points-admin",
        email="points-admin@example.com",
        phone="13800000101",
        password="Admin@123456",
    )
    user_headers = register_and_login(
        client,
        username="points-buyer",
        email="points-buyer@example.com",
        phone="13800000102",
        password="Buyer@123456",
    )

    profile_resp = client.get("/api/store/me", headers=user_headers)
    assert profile_resp.status_code == 200
    customer_id = profile_resp.json()["customer_id"]

    adjust_resp = client.post(
        f"/api/customers/{customer_id}/points/adjust",
        json={"points_change": 80, "description": "手动补积分"},
        headers=admin_headers,
    )
    assert adjust_resp.status_code == 200
    assert adjust_resp.json()["points"] == 80

    session_factory = client.app.state.testing_session_factory
    with session_factory() as db:
        customer = db.scalar(select(Customer).where(Customer.id == customer_id))
        assert customer is not None
        assert customer.points == 80
        record = db.scalar(
            select(PointsRecord)
            .where(PointsRecord.customer_id == customer_id)
            .order_by(PointsRecord.id.desc())
        )
        assert record is not None
        assert record.type == "adjust"
        assert record.points_change == 80
        assert record.balance_after == 80
        assert record.source == "admin"
