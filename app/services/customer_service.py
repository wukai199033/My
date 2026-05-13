from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
import json
import logging
from threading import Event, Lock, Thread
from uuid import uuid4

from fastapi import WebSocket

from app.core import cache

logger = logging.getLogger(__name__)
CUSTOMER_SERVICE_EVENT_CHANNEL = "customer_service:events"
CUSTOMER_SERVICE_INSTANCE_ID = uuid4().hex


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CustomerServiceConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[int, set[WebSocket]] = defaultdict(set)
        self._socket_meta: dict[int, tuple[int, str | None, int | None]] = {}
        self._staff_connections_by_conversation: dict[int, int] = defaultdict(int)
        self._lock = asyncio.Lock()
        self._presence_lock = Lock()
        self._staff_presence: dict[int, datetime] = {}
        self._staff_socket_counts: dict[int, int] = defaultdict(int)

    async def connect(
        self,
        conversation_id: int,
        websocket: WebSocket,
        *,
        sender_type: str | None = None,
        sender_id: int | None = None,
    ) -> None:
        async with self._lock:
            self._connections[conversation_id].add(websocket)
            self._socket_meta[id(websocket)] = (conversation_id, sender_type, sender_id)
            if sender_type == "staff":
                self._staff_connections_by_conversation[conversation_id] += 1
        if sender_type == "staff" and sender_id is not None:
            with self._presence_lock:
                self._staff_socket_counts[sender_id] += 1
                self._staff_presence[sender_id] = _utcnow()

    async def disconnect(
        self,
        conversation_id: int,
        websocket: WebSocket,
        *,
        sender_type: str | None = None,
        sender_id: int | None = None,
    ) -> None:
        meta = self._socket_meta.pop(id(websocket), None)
        resolved_conversation_id = meta[0] if meta else conversation_id
        resolved_sender_type = sender_type if sender_type is not None else (meta[1] if meta else None)
        resolved_sender_id = sender_id if sender_id is not None else (meta[2] if meta else None)
        async with self._lock:
            sockets = self._connections.get(resolved_conversation_id)
            if sockets:
                sockets.discard(websocket)
                if not sockets:
                    self._connections.pop(resolved_conversation_id, None)
            if resolved_sender_type == "staff":
                current = max(0, self._staff_connections_by_conversation.get(resolved_conversation_id, 0) - 1)
                if current:
                    self._staff_connections_by_conversation[resolved_conversation_id] = current
                else:
                    self._staff_connections_by_conversation.pop(resolved_conversation_id, None)
        if resolved_sender_type == "staff" and resolved_sender_id is not None:
            with self._presence_lock:
                current = max(0, self._staff_socket_counts.get(resolved_sender_id, 0) - 1)
                if current:
                    self._staff_socket_counts[resolved_sender_id] = current
                else:
                    self._staff_socket_counts.pop(resolved_sender_id, None)

    async def broadcast(self, conversation_id: int, payload: dict) -> None:
        sockets = list(self._connections.get(conversation_id, set()))
        if not sockets:
            return

        async def send_one(socket: WebSocket) -> WebSocket | None:
            try:
                await socket.send_json(payload)
            except Exception:
                return socket
            return None

        stale = [socket for socket in await asyncio.gather(*(send_one(socket) for socket in sockets)) if socket is not None]
        for socket in stale:
            await self.disconnect(conversation_id, socket)

    def touch_staff_presence(self, user_id: int) -> None:
        with self._presence_lock:
            self._staff_presence[user_id] = _utcnow()

    def get_online_staff_count(self, ttl_seconds: int = 45) -> int:
        now = _utcnow()
        with self._presence_lock:
            expired = [
                user_id
                for user_id, last_seen in self._staff_presence.items()
                if (now - last_seen).total_seconds() > ttl_seconds and self._staff_socket_counts.get(user_id, 0) <= 0
            ]
            for user_id in expired:
                self._staff_presence.pop(user_id, None)
            return sum(
                1
                for user_id, last_seen in self._staff_presence.items()
                if self._staff_socket_counts.get(user_id, 0) > 0 or (now - last_seen).total_seconds() <= ttl_seconds
            )

    def has_staff_connection(self, conversation_id: int) -> bool:
        return self._staff_connections_by_conversation.get(conversation_id, 0) > 0

    async def reset_runtime_state(self) -> None:
        async with self._lock:
            self._connections.clear()
            self._socket_meta.clear()
            self._staff_connections_by_conversation.clear()
        with self._presence_lock:
            self._staff_presence.clear()
            self._staff_socket_counts.clear()


customer_service_manager = CustomerServiceConnectionManager()
_customer_service_bridge_thread: Thread | None = None
_customer_service_bridge_stop = Event()
_customer_service_bridge_lock = Lock()


def dispatch_customer_service_event(conversation_id: int, payload: dict) -> None:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(customer_service_manager.broadcast(conversation_id, payload))
        return
    loop.create_task(customer_service_manager.broadcast(conversation_id, payload))


def publish_customer_service_event(conversation_id: int, payload: dict) -> None:
    dispatch_customer_service_event(conversation_id, payload)
    message = {
        "conversation_id": conversation_id,
        "payload": payload,
        "source_id": CUSTOMER_SERVICE_INSTANCE_ID,
    }
    try:
        cache.redis_client.publish(CUSTOMER_SERVICE_EVENT_CHANNEL, json.dumps(message, default=str))
    except Exception as exc:
        logger.warning("customer-service realtime publish failed: %s", exc)


def _customer_service_bridge_loop() -> None:
    pubsub = None
    try:
        pubsub = cache.redis_client.pubsub()
        pubsub.subscribe(CUSTOMER_SERVICE_EVENT_CHANNEL)
        while not _customer_service_bridge_stop.is_set():
            message = pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if not message or message.get("type") != "message":
                continue
            raw_payload = message.get("data")
            if not raw_payload:
                continue
            try:
                envelope = json.loads(raw_payload)
                conversation_id = int(envelope.get("conversation_id") or 0)
                payload = envelope.get("payload") or {}
                source_id = str(envelope.get("source_id") or "")
            except Exception:
                logger.warning("invalid customer-service realtime payload: %s", raw_payload)
                continue
            if source_id == CUSTOMER_SERVICE_INSTANCE_ID:
                continue
            if conversation_id <= 0 or not isinstance(payload, dict):
                continue
            dispatch_customer_service_event(conversation_id, payload)
    except Exception as exc:
        logger.warning("customer-service realtime bridge stopped unexpectedly: %s", exc)
    finally:
        try:
            if pubsub is not None:
                pubsub.close()
        except Exception:
            pass


def start_customer_service_realtime_bridge() -> None:
    global _customer_service_bridge_thread
    with _customer_service_bridge_lock:
        if _customer_service_bridge_thread and _customer_service_bridge_thread.is_alive():
            return
        _customer_service_bridge_stop.clear()
        _customer_service_bridge_thread = Thread(
            target=_customer_service_bridge_loop,
            name="customer-service-realtime-bridge",
            daemon=True,
        )
        _customer_service_bridge_thread.start()


def stop_customer_service_realtime_bridge() -> None:
    global _customer_service_bridge_thread
    with _customer_service_bridge_lock:
        _customer_service_bridge_stop.set()
        if _customer_service_bridge_thread and _customer_service_bridge_thread.is_alive():
            _customer_service_bridge_thread.join(timeout=2)
        _customer_service_bridge_thread = None
