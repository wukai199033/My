from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.entities import PaymentChannel


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_id: int
    channel: PaymentChannel
    amount: Decimal
    transaction_id: str | None = None
    status: str
    callback_payload: dict[str, Any] | None = None
    paid_at: datetime | None = None


class PaymentQueryResponse(BaseModel):
    payment_id: int
    remote_status: str
    detail: str
