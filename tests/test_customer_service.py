from __future__ import annotations

import asyncio
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.entities import CustomerServiceConversation, CustomerServiceMessage, CustomerServiceSetting
from app.services.customer_service import customer_service_manager


def auth_token(client: TestClient) -> str:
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
    return login_resp.json()["access_token"]


def auth_headers(client: TestClient) -> dict[str, str]:
    token = auth_token(client)
    return {"Authorization": f"Bearer {token}"}


def test_customer_service_conversation_creation_and_welcome_message(client: TestClient) -> None:
    visitor_identifier = "visitor-test-001"

    create_resp = client.post(
        "/api/cs/conversations",
        json={"visitor_identifier": visitor_identifier},
    )
    assert create_resp.status_code == 200
    conversation = create_resp.json()
    assert conversation["visitor_identifier"] == visitor_identifier
    assert conversation["status"] == "active"
    assert conversation["last_message_preview"] == "您好，欢迎来到在线客服，我们会尽快回复您。"

    duplicate_resp = client.post(
        "/api/cs/conversations",
        json={"visitor_identifier": visitor_identifier},
    )
    assert duplicate_resp.status_code == 200
    assert duplicate_resp.json()["id"] == conversation["id"]

    messages_resp = client.get(
        f"/api/cs/conversations/{conversation['id']}/messages",
        params={"visitor_identifier": visitor_identifier},
    )
    assert messages_resp.status_code == 200
    messages = messages_resp.json()
    assert len(messages) == 1
    assert messages[0]["sender_type"] == "staff"
    assert messages[0]["content"] == "您好，欢迎来到在线客服，我们会尽快回复您。"


def test_customer_service_staff_management_and_rest_message_flow(client: TestClient) -> None:
    headers = auth_headers(client)
    visitor_identifier = "visitor-rest-flow"

    conversation_resp = client.post(
        "/api/cs/conversations",
        json={"visitor_identifier": visitor_identifier},
    )
    assert conversation_resp.status_code == 200
    conversation = conversation_resp.json()

    visitor_msg_resp = client.post(
        f"/api/cs/conversations/{conversation['id']}/messages",
        params={"visitor_identifier": visitor_identifier},
        json={"content": "你好，我想咨询库存", "message_type": "text"},
    )
    assert visitor_msg_resp.status_code == 200
    assert visitor_msg_resp.json()["sender_type"] == "customer"

    list_resp = client.get("/api/cs/conversations?page=1&page_size=10", headers=headers)
    assert list_resp.status_code == 200
    list_payload = list_resp.json()
    assert list_payload["total"] == 1
    assert list_payload["items"][0]["unread_count"] == 1

    assign_resp = client.put(
        f"/api/cs/conversations/{conversation['id']}/assign",
        json={"assigned_to": 1},
        headers=headers,
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["assigned_to"] == 1
    assert assign_resp.json()["assigned_to_name"] == "admin"

    staff_messages_resp = client.get(f"/api/cs/conversations/{conversation['id']}/messages", headers=headers)
    assert staff_messages_resp.status_code == 200
    staff_messages = staff_messages_resp.json()
    assert [item["content"] for item in staff_messages][-1] == "你好，我想咨询库存"

    refreshed_list_resp = client.get("/api/cs/conversations?page=1&page_size=10", headers=headers)
    assert refreshed_list_resp.status_code == 200
    assert refreshed_list_resp.json()["items"][0]["unread_count"] == 0

    reply_resp = client.post(
        f"/api/cs/conversations/{conversation['id']}/messages",
        json={"content": "当前商品还有现货", "message_type": "text"},
        headers=headers,
    )
    assert reply_resp.status_code == 200
    assert reply_resp.json()["sender_type"] == "staff"

    close_resp = client.put(f"/api/cs/conversations/{conversation['id']}/close", headers=headers)
    assert close_resp.status_code == 200
    assert close_resp.json()["status"] == "closed"

    closed_send_resp = client.post(
        f"/api/cs/conversations/{conversation['id']}/messages",
        json={"content": "关闭后不能再发", "message_type": "text"},
        headers=headers,
    )
    assert closed_send_resp.status_code == 409


def test_customer_service_unread_summary_and_live_read_sync(client: TestClient) -> None:
    headers = auth_headers(client)
    visitor_identifier = "visitor-unread-summary"

    conversation_resp = client.post(
        "/api/cs/conversations",
        json={"visitor_identifier": visitor_identifier},
    )
    assert conversation_resp.status_code == 200
    conversation = conversation_resp.json()

    first_message_resp = client.post(
        f"/api/cs/conversations/{conversation['id']}/messages",
        params={"visitor_identifier": visitor_identifier},
        json={"content": "请问什么时候发货", "message_type": "text"},
    )
    assert first_message_resp.status_code == 200
    assert first_message_resp.json()["is_read"] is False

    unread_summary_resp = client.get("/api/cs/unread-summary", headers=headers)
    assert unread_summary_resp.status_code == 200
    assert unread_summary_resp.json()["total_unread"] == 1
    assert unread_summary_resp.json()["by_conversation"][str(conversation["id"])] == 1

    read_resp = client.get(f"/api/cs/conversations/{conversation['id']}/messages", headers=headers)
    assert read_resp.status_code == 200

    cleared_summary_resp = client.get("/api/cs/unread-summary", headers=headers)
    assert cleared_summary_resp.status_code == 200
    assert cleared_summary_resp.json()["total_unread"] == 0
    assert str(conversation["id"]) not in cleared_summary_resp.json()["by_conversation"]

    class FakeWebSocket:
        async def send_json(self, payload: dict) -> None:
            return None

    live_socket = FakeWebSocket()
    asyncio.run(customer_service_manager.connect(conversation["id"], live_socket, sender_type="staff", sender_id=1))  # type: ignore[arg-type]
    try:
        live_message_resp = client.post(
            f"/api/cs/conversations/{conversation['id']}/messages",
            params={"visitor_identifier": visitor_identifier},
            json={"content": "我还想改一下收货地址", "message_type": "text"},
        )
        assert live_message_resp.status_code == 200
        assert live_message_resp.json()["is_read"] is True

        live_summary_resp = client.get("/api/cs/unread-summary", headers=headers)
        assert live_summary_resp.status_code == 200
        assert live_summary_resp.json()["total_unread"] == 0
    finally:
        asyncio.run(customer_service_manager.disconnect(conversation["id"], live_socket, sender_type="staff", sender_id=1))  # type: ignore[arg-type]


def test_customer_service_settings_crud(client: TestClient) -> None:
    headers = auth_headers(client)

    get_resp = client.get("/api/cs/settings")
    assert get_resp.status_code == 200
    assert get_resp.json()["working_hours"] == "09:00-18:00"

    update_resp = client.put(
        "/api/cs/settings",
        json={
            "working_hours": "10:00-20:00",
            "welcome_message": "您好，请问需要什么帮助？",
            "offline_message": "当前不在线，请留言。",
        },
        headers=headers,
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["working_hours"] == "10:00-20:00"
    assert update_resp.json()["welcome_message"] == "您好，请问需要什么帮助？"
    assert update_resp.json()["updated_by"] == 1

    refreshed_resp = client.get("/api/cs/settings")
    assert refreshed_resp.status_code == 200
    assert refreshed_resp.json()["offline_message"] == "当前不在线，请留言。"


def test_customer_service_availability_presence_and_deduplication(client: TestClient) -> None:
    token = auth_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    visitor_identifier = "visitor-presence-flow"

    update_resp = client.put(
        "/api/cs/settings",
        json={
            "working_hours": "10:00-22:00",
            "welcome_message": "您好，客服在线中。",
            "offline_message": "当前客服暂不在线，请留言。",
        },
        headers=headers,
    )
    assert update_resp.status_code == 200

    availability_resp = client.get("/api/cs/availability")
    assert availability_resp.status_code == 200
    assert availability_resp.json()["online"] is False
    assert availability_resp.json()["message"] == "当前客服暂不在线，请留言。"

    presence_resp = client.post("/api/cs/staff/presence", headers=headers)
    assert presence_resp.status_code == 200
    assert presence_resp.json()["online"] is True
    assert presence_resp.json()["active_staff_count"] == 1

    conversation_resp = client.post(
        "/api/cs/conversations",
        json={"visitor_identifier": visitor_identifier},
    )
    assert conversation_resp.status_code == 200
    conversation = conversation_resp.json()

    client_message_id = "dedupe-message-1"
    first_send_resp = client.post(
        f"/api/cs/conversations/{conversation['id']}/messages",
        params={"visitor_identifier": visitor_identifier},
        json={"content": "我想咨询发货进度", "message_type": "text", "client_message_id": client_message_id},
    )
    assert first_send_resp.status_code == 200

    repeated_send_resp = client.post(
        f"/api/cs/conversations/{conversation['id']}/messages",
        params={"visitor_identifier": visitor_identifier},
        json={"content": "我想咨询发货进度", "message_type": "text", "client_message_id": client_message_id},
    )
    assert repeated_send_resp.status_code == 200
    assert repeated_send_resp.json()["id"] == first_send_resp.json()["id"]

    sync_resp = client.get(
        f"/api/cs/conversations/{conversation['id']}/messages",
        params={"visitor_identifier": visitor_identifier, "after_id": first_send_resp.json()["id"] - 1},
    )
    assert sync_resp.status_code == 200
    assert [item["id"] for item in sync_resp.json()] == [first_send_resp.json()["id"]]


@pytest.mark.anyio
async def test_customer_service_websocket_pressure_delivery_and_latency() -> None:
    class FakeWebSocket:
        def __init__(self) -> None:
            self.payloads: list[dict] = []
            self.latency_ms: list[float] = []

        async def send_json(self, payload: dict) -> None:
            self.payloads.append(payload)
            self.latency_ms.append((time.perf_counter() - float(payload["_sent_at"])) * 1000)

    conversation_id = 9001
    visitor_socket = FakeWebSocket()
    staff_socket = FakeWebSocket()
    total_events = 100

    await customer_service_manager.connect(conversation_id, visitor_socket)  # type: ignore[arg-type]
    await customer_service_manager.connect(conversation_id, staff_socket, sender_type="staff", sender_id=1)  # type: ignore[arg-type]
    try:
        for index in range(total_events):
            await customer_service_manager.broadcast(
                conversation_id,
                {
                    "type": "message",
                    "message": {"id": index + 1, "content": f"message-{index}"},
                    "_sent_at": time.perf_counter(),
                },
            )
        await asyncio.sleep(0)
    finally:
        await customer_service_manager.disconnect(conversation_id, visitor_socket)  # type: ignore[arg-type]
        await customer_service_manager.disconnect(conversation_id, staff_socket, sender_type="staff", sender_id=1)  # type: ignore[arg-type]

    assert len(visitor_socket.payloads) == total_events
    assert len(staff_socket.payloads) == total_events
    assert max(visitor_socket.latency_ms + staff_socket.latency_ms) < 500


def test_customer_service_schema_is_auto_repaired_when_tables_are_missing(client: TestClient) -> None:
    del client
    testing_session_factory = app.state.testing_session_factory
    db = testing_session_factory()
    bind = db.get_bind()
    CustomerServiceMessage.__table__.drop(bind=bind, checkfirst=True)
    CustomerServiceConversation.__table__.drop(bind=bind, checkfirst=True)
    CustomerServiceSetting.__table__.drop(bind=bind, checkfirst=True)
    db.close()

    with TestClient(app) as repaired_client:
        get_resp = repaired_client.get("/api/cs/settings")
        assert get_resp.status_code == 200
        assert get_resp.json()["working_hours"] == "09:00-18:00"
