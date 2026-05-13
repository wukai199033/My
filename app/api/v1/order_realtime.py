from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.cart import resolve_customer_for_user
from app.core.config import settings
from app.db.session import SessionLocal
from app.models.entities import User
from app.services.order_realtime import order_realtime_manager


ws_router = APIRouter(tags=["order-realtime"])


def _decode_user_from_token(token: str, db: Session) -> User:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        user_id = int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid order realtime token") from None
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Order realtime user not found")
    return user


@ws_router.websocket("/ws/store/orders")
async def storefront_order_ws(
    websocket: WebSocket,
    token: str | None = Query(default=None),
) -> None:
    db = SessionLocal()
    customer_id: int | None = None
    try:
        if not token:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Order realtime auth required")
            return
        user = _decode_user_from_token(token, db)
        customer = resolve_customer_for_user(db, user)
        customer_id = customer.id
        await websocket.accept()
        await order_realtime_manager.connect(customer_id, websocket)
        await websocket.send_json({"type": "connected", "customer_id": customer_id})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    except HTTPException as exc:
        if websocket.client_state.name == "CONNECTED":
            await websocket.send_json({"type": "error", "detail": exc.detail})
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason=str(exc.detail))
    except Exception:
        if websocket.client_state.name == "CONNECTED":
            await websocket.send_json({"type": "error", "detail": "Order realtime websocket disconnected unexpectedly"})
            await websocket.close(code=status.WS_1011_INTERNAL_ERROR)
    finally:
        if customer_id is not None:
            await order_realtime_manager.disconnect(customer_id, websocket)
        db.close()
