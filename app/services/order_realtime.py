from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
import json
import logging
from threading import Event, Lock, Thread

from fastapi import WebSocket

from app.core.cache import redis_client

logger = logging.getLogger(__name__)
AFTER_SALE_EVENT_CHANNEL = "after_sale:events"


class OrderRealtimeConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[int, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, customer_id: int, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections[customer_id].add(websocket)

    async def disconnect(self, customer_id: int, websocket: WebSocket) -> None:
        async with self._lock:
            sockets = self._connections.get(customer_id)
            if not sockets:
                return
            sockets.discard(websocket)
            if not sockets:
                self._connections.pop(customer_id, None)

    async def broadcast(self, customer_id: int, payload: dict) -> None:
        sockets = list(self._connections.get(customer_id, set()))
        stale: list[WebSocket] = []
        for socket in sockets:
            try:
                await socket.send_json(payload)
            except Exception:
                stale.append(socket)
        for socket in stale:
            await self.disconnect(customer_id, socket)


order_realtime_manager = OrderRealtimeConnectionManager()
_after_sale_bridge_thread: Thread | None = None
_after_sale_bridge_stop = Event()
_after_sale_bridge_lock = Lock()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def build_order_event_payload(*, event: str, order_id: int, order_no: str, customer_id: int, detail: dict | None = None) -> dict:
    return {
        "type": event,
        "customer_id": customer_id,
        "order_id": order_id,
        "order_no": order_no,
        "occurred_at": _utcnow().isoformat(),
        "detail": detail or {},
    }


def dispatch_order_event(customer_id: int, payload: dict) -> None:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(order_realtime_manager.broadcast(customer_id, payload))
        return
    loop.create_task(order_realtime_manager.broadcast(customer_id, payload))


def _after_sale_event_bridge_loop() -> None:
    pubsub = None
    try:
        pubsub = redis_client.pubsub()
        pubsub.subscribe(AFTER_SALE_EVENT_CHANNEL)
        while not _after_sale_bridge_stop.is_set():
            message = pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if not message or message.get("type") != "message":
                continue
            raw_payload = message.get("data")
            if not raw_payload:
                continue
            try:
                payload = json.loads(raw_payload)
                customer_id = int(payload.get("customer_id") or 0)
            except Exception:
                logger.warning("invalid after-sale realtime payload: %s", raw_payload)
                continue
            if customer_id <= 0:
                continue
            dispatch_order_event(customer_id, payload)
    except Exception as exc:
        logger.warning("after-sale realtime bridge stopped unexpectedly: %s", exc)
    finally:
        try:
            if pubsub is not None:
                pubsub.close()
        except Exception:
            pass


def start_after_sale_realtime_bridge() -> None:
    global _after_sale_bridge_thread
    with _after_sale_bridge_lock:
        if _after_sale_bridge_thread and _after_sale_bridge_thread.is_alive():
            return
        _after_sale_bridge_stop.clear()
        _after_sale_bridge_thread = Thread(
            target=_after_sale_event_bridge_loop,
            name="after-sale-realtime-bridge",
            daemon=True,
        )
        _after_sale_bridge_thread.start()


def stop_after_sale_realtime_bridge() -> None:
    global _after_sale_bridge_thread
    with _after_sale_bridge_lock:
        _after_sale_bridge_stop.set()
        if _after_sale_bridge_thread and _after_sale_bridge_thread.is_alive():
            _after_sale_bridge_thread.join(timeout=2)
        _after_sale_bridge_thread = None
