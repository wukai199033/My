from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.core.security import get_password_hash, verify_password
from app.services.access_control import collect_permission_codes, evaluate_password_strength, validate_password_strength, validate_username


def superuser_headers(client: TestClient) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": "root-admin",
            "email": "root-admin@example.com",
            "phone": "13800000111",
            "password": "Admin@123456",
        },
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": "root-admin", "password": "Admin@123456"})
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def member_headers(client: TestClient, username: str, email: str) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "phone": "13800000112",
            "password": "Member@123456",
        },
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": username, "password": "Member@123456"})
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def test_validate_username_and_password_rules() -> None:
    assert validate_username("运营_主管-01") == "运营_主管-01"

    strong = evaluate_password_strength("StrongPass@123")
    assert strong.score >= 4
    assert strong.label in {"medium", "strong"}

    validate_password_strength("StrongPass@123")

    try:
        validate_username("ab")
    except ValueError as exc:
        assert "3-50 位" in str(exc)
    else:
        raise AssertionError("expected username validation error")

    try:
        validate_password_strength("weakpass")
    except ValueError as exc:
        assert "新密码强度不足" in str(exc)
    else:
        raise AssertionError("expected password validation error")


def test_hashing_and_permission_calculation() -> None:
    hashed = get_password_hash("StrongPass@123")
    assert hashed != "StrongPass@123"
    assert verify_password("StrongPass@123", hashed) is True
    assert verify_password("WrongPass@123", hashed) is False

    user = SimpleNamespace(
        roles=[
            SimpleNamespace(
                permissions=[
                    SimpleNamespace(code="menu:system:user-management"),
                    SimpleNamespace(code="role:create"),
                ]
            ),
            SimpleNamespace(
                permissions=[
                    SimpleNamespace(code="role:create"),
                    SimpleNamespace(code="button:role:update"),
                ]
            ),
        ]
    )
    assert collect_permission_codes(user) == {
        "menu:system:user-management",
        "role:create",
        "button:role:update",
    }


def test_access_control_api_flow_records_audit_logs(client: TestClient) -> None:
    admin = superuser_headers(client)
    member = member_headers(client, "target-user", "target-user@example.com")
    assert member["Authorization"]

    role_resp = client.post(
        "/api/roles",
        json={"name": "运营主管", "code": "ops_manager", "description": "负责配置营销和用户"},
        headers=admin,
    )
    assert role_resp.status_code == 200
    role = role_resp.json()

    permissions_resp = client.get("/api/permissions", headers=admin)
    assert permissions_resp.status_code == 200
    permission_codes = [item["code"] for item in permissions_resp.json()]
    assert "role:create" in permission_codes
    assert "menu:system:user-management" in permission_codes

    assign_permissions_resp = client.post(
        f"/api/roles/{role['id']}/permissions",
        json={
            "permission_codes": [
                "menu:system:user-management",
                "button:user:update-username",
                "user:read",
            ],
            "reason": "初始化角色权限",
        },
        headers=admin,
    )
    assert assign_permissions_resp.status_code == 200
    assert len(assign_permissions_resp.json()["permissions"]) == 3

    users_resp = client.get("/api/users?page=1&page_size=20", headers=admin)
    assert users_resp.status_code == 200
    users_body = users_resp.json()
    target_user = next(item for item in users_body["items"] if item["username"] == "target-user")

    check_resp = client.get("/api/users/check-username", params={"username": "renamed-user", "exclude_user_id": target_user["id"]}, headers=admin)
    assert check_resp.status_code == 200
    assert check_resp.json()["available"] is True

    update_username_resp = client.patch(
        f"/api/users/{target_user['id']}/username",
        json={"username": "renamed-user", "reason": "修正账号命名"},
        headers=admin,
    )
    assert update_username_resp.status_code == 200
    assert update_username_resp.json()["username"] == "renamed-user"

    batch_role_resp = client.post(
        "/api/users/roles/batch",
        json={
            "user_ids": [target_user["id"]],
            "role_ids": [role["id"]],
            "action": "bind",
            "reason": "批量授权",
        },
        headers=admin,
    )
    assert batch_role_resp.status_code == 200
    assert batch_role_resp.json()["affected_count"] == 1

    expire_resp = client.post(
        f"/api/users/{target_user['id']}/force-password-expire",
        json={"reason": "安全整改"},
        headers=admin,
    )
    assert expire_resp.status_code == 200
    assert expire_resp.json()["security_policy"]["must_change_password"] is True

    change_password_resp = client.post(
        "/api/users/change-password",
        json={
            "current_password": "Admin@123456",
            "new_password": "Admin@123456A!",
            "confirm_password": "Admin@123456A!",
        },
        headers=admin,
    )
    assert change_password_resp.status_code == 200
    assert change_password_resp.json()["security_policy"]["password_version"] >= 2

    audit_resp = client.get("/api/audit-logs?limit=20", headers=admin)
    assert audit_resp.status_code == 200
    actions = [item["action"] for item in audit_resp.json()]
    assert "role.create" in actions
    assert "role.assign_permissions" in actions
    assert "user.update_username" in actions
    assert "user.roles.bind" in actions
    assert "user.force_password_expire" in actions
    assert "user.change_password" in actions
