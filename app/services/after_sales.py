from __future__ import annotations

import csv
import io
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from urllib.parse import urlencode
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import Select, and_, case, func, or_, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.entities import (
    AfterSale,
    AfterSaleEvidence,
    AfterSaleEvidenceType,
    AfterSaleTransactionTrace,
    AfterSaleStatus,
    AfterSaleType,
    CouponTemplate,
    Customer,
    LogisticsCompany,
    Order,
    OrderItem,
    OrderStatus,
    Payment,
    PaymentChannel,
    PaymentStatus,
    Product,
    ProductSku,
    RefundRecord,
    RefundRecordStatus,
    ReturnStatus,
    ReturnWarehouse,
    RiskFlag,
    ShipAddress,
    ShippingStatus,
    User,
)
from app.schemas.after_sale import (
    AdminAfterSaleQualityInspectRequest,
    AdminAfterSaleListItemResponse,
    AfterSaleDashboardMetric,
    AfterSaleDashboardResponse,
    AfterSaleDetailResponse,
    AfterSaleEvidenceResponse,
    AfterSaleListItemResponse,
    AfterSaleLogResponse,
    AfterSaleReturnShipSubmitResponse,
    RefundRecordResponse,
    ReturnWarehouseResponse,
)
from app.schemas.order import OrderItemResponse, OrderResponse
from app.core.config import settings
from app.services.after_sale_async import dispatch_after_sale_pipeline, enqueue_after_sale_side_effect
from app.services.after_sale_enterprise import (
    FLOW_STATUS_BY_STATUS,
    build_signed_return_snapshot,
    contains_sensitive_words,
    create_trace_id,
    ensure_after_sale_type_available,
    generate_refund_snowflake,
    publish_after_sale_event,
    record_transaction_trace,
    sync_flow_status,
    validate_flow_transition,
    validate_logistics_waybill,
    verify_return_snapshot_token,
)
from app.services.coupons import issue_coupon_instances
from app.services.logistics_tracking import LogisticsTrackingResult, query_tracking
from app.services.payment_gateways import get_payment_gateway

logger = logging.getLogger(__name__)

AFTER_SALE_WINDOW_DAYS = 15
AUTO_APPROVE_REFUND_THRESHOLD = Decimal("100")
RETURN_TIMEOUT_DAYS = 7
DEFAULT_AFTER_SALE_REASONS = [
    "商品质量问题",
    "少件漏发",
    "发错货/破损",
    "物流异常",
    "七天无理由",
    "价格保护",
    "补偿申请",
]


@dataclass
class PaginationResult:
    items: list[AfterSale]
    total: int
    page: int
    page_size: int


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_timezone(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def build_after_sale_query() -> Select[tuple[AfterSale]]:
    order_loader = joinedload(AfterSale.order)
    return (
        select(AfterSale)
        .options(
            order_loader.joinedload(Order.customer),
            order_loader.joinedload(Order.logistics_company),
            order_loader.joinedload(Order.ship_address),
            order_loader.selectinload(Order.items),
            joinedload(AfterSale.order_item),
            joinedload(AfterSale.customer),
            joinedload(AfterSale.handler),
            joinedload(AfterSale.return_warehouse),
            joinedload(AfterSale.coupon_template),
            selectinload(AfterSale.logs),
            selectinload(AfterSale.evidences),
            selectinload(AfterSale.refund_records),
        )
        .order_by(AfterSale.id.desc())
    )


def build_after_sale_detail_query() -> Select[tuple[AfterSale]]:
    order_loader = joinedload(AfterSale.order)
    return select(AfterSale).options(
        order_loader.joinedload(Order.logistics_company),
        order_loader.joinedload(Order.ship_address),
        order_loader.selectinload(Order.items),
        joinedload(AfterSale.order_item),
        joinedload(AfterSale.return_warehouse),
        selectinload(AfterSale.logs),
        selectinload(AfterSale.evidences),
        selectinload(AfterSale.refund_records),
    )


def get_after_sale_or_404(db: Session, after_sale_id: int) -> AfterSale:
    after_sale = db.scalar(build_after_sale_detail_query().where(AfterSale.id == after_sale_id))
    if after_sale is None:
        raise HTTPException(status_code=404, detail="After-sale order not found")
    return after_sale


def get_customer_after_sale_or_404(db: Session, after_sale_id: int, customer_id: int) -> AfterSale:
    after_sale = db.scalar(build_after_sale_detail_query().where(AfterSale.id == after_sale_id, AfterSale.user_id == customer_id))
    if after_sale is None:
        raise HTTPException(status_code=404, detail="After-sale order not found")
    return after_sale


def get_after_sale_write_or_404(db: Session, after_sale_id: int) -> AfterSale:
    after_sale = db.scalar(select(AfterSale).where(AfterSale.id == after_sale_id))
    if after_sale is None:
        raise HTTPException(status_code=404, detail="After-sale order not found")
    return after_sale


def get_customer_after_sale_write_or_404(db: Session, after_sale_id: int, customer_id: int) -> AfterSale:
    after_sale = db.scalar(select(AfterSale).where(AfterSale.id == after_sale_id, AfterSale.user_id == customer_id))
    if after_sale is None:
        raise HTTPException(status_code=404, detail="After-sale order not found")
    return after_sale


def _append_system_note(after_sale: AfterSale, note: str) -> None:
    current = (after_sale.system_note or "").strip()
    after_sale.system_note = f"{current}\n{note}".strip() if current else note


def log_after_sale_action(
    db: Session,
    after_sale: AfterSale,
    action: str,
    operator: str,
    content: str,
    *,
    from_flow_status: int | None = None,
    to_flow_status: int | None = None,
    duration_ms: float | None = None,
    detail: dict | None = None,
) -> None:
    enqueue_after_sale_side_effect(
        db,
        {
            "type": "log",
            "after_sale_id": after_sale.id,
            "action": action,
            "operator": operator,
            "content": content,
            "from_flow_status": from_flow_status,
            "to_flow_status": to_flow_status,
            "duration_ms": duration_ms,
            "trace_id": after_sale.trace_id,
            "detail": detail,
        },
    )
    logger.info("after-sale %s %s by %s: %s", after_sale.after_sale_no, action, operator, content)


def push_after_sale_message(db: Session, after_sale: AfterSale, title: str, content: str) -> None:
    enqueue_after_sale_side_effect(
        db,
        {
            "type": "notification",
            "customer_id": after_sale.user_id,
            "after_sale_id": after_sale.id,
            "after_sale_no": after_sale.after_sale_no,
            "title": title,
            "content": content,
        },
    )
    logger.info("after-sale notification [%s] %s -> %s", title, after_sale.after_sale_no, content)


def set_after_sale_status(
    db: Session,
    after_sale: AfterSale,
    *,
    status: AfterSaleStatus,
    operator: str,
    action: str,
    content: str,
    finished: bool = False,
) -> None:
    previous_flow_status = after_sale.flow_status
    after_sale.status = status
    sync_flow_status(after_sale)
    validate_flow_transition(previous_flow_status, after_sale.flow_status)
    after_sale.status_version += 1
    if finished:
        after_sale.finished_at = utcnow()
    log_after_sale_action(
        db,
        after_sale,
        action,
        operator,
        content,
        from_flow_status=previous_flow_status,
        to_flow_status=after_sale.flow_status,
    )
    push_after_sale_message(db, after_sale, action, content)
    if (previous_flow_status, after_sale.flow_status) in {(0, 1), (1, 3), (2, 3), (3, 4)}:
        publish_after_sale_event(
            db,
            after_sale,
            event="after_sale.status_changed",
            detail={
                "from_flow_status": previous_flow_status,
                "to_flow_status": after_sale.flow_status,
                "status": after_sale.status.value,
                "status_version": after_sale.status_version,
            },
        )
    record_transaction_trace(
        db,
        after_sale=after_sale,
        branch_name="status_update",
        branch_status="success",
        payload={
            "action": action,
            "from_flow_status": previous_flow_status,
            "to_flow_status": after_sale.flow_status,
            "status": after_sale.status.value,
        },
    )


def enqueue_after_sale_status_side_effects(
    db: Session,
    *,
    after_sale: AfterSale,
    previous_flow_status: int,
    next_flow_status: int,
    next_status: AfterSaleStatus,
    next_status_version: int,
    operator: str,
    action: str,
    content: str,
    detail: dict | None = None,
) -> None:
    log_after_sale_action(
        db,
        after_sale,
        action,
        operator,
        content,
        from_flow_status=previous_flow_status,
        to_flow_status=next_flow_status,
        detail=detail,
    )
    push_after_sale_message(db, after_sale, action, content)
    if (previous_flow_status, next_flow_status) in {(0, 1), (1, 3), (2, 3), (3, 4)}:
        publish_after_sale_event(
            db,
            after_sale,
            event="after_sale.status_changed",
            detail={
                "from_flow_status": previous_flow_status,
                "to_flow_status": next_flow_status,
                "status": next_status.value,
                "status_version": next_status_version,
            },
        )
    record_transaction_trace(
        db,
        after_sale=after_sale,
        branch_name="status_update",
        branch_status="success",
        payload={
            "action": action,
            "from_flow_status": previous_flow_status,
            "to_flow_status": next_flow_status,
            "status": next_status.value,
        },
    )


def assess_risk_profile(db: Session, customer: Customer, order: Order) -> dict:
    recent_after_sales = db.scalar(
        select(func.count(AfterSale.id)).where(AfterSale.user_id == customer.id, AfterSale.created_at >= utcnow() - timedelta(days=30))
    ) or 0
    rejected_after_sales = db.scalar(
        select(func.count(AfterSale.id)).where(AfterSale.user_id == customer.id, AfterSale.status == AfterSaleStatus.rejected)
    ) or 0
    same_address_multi_accounts = db.scalar(
        select(func.count(func.distinct(Order.customer_id))).where(
            Order.delivery_phone == order.delivery_phone,
            Order.delivery_detail == order.delivery_detail,
        )
    ) or 0
    tags: list[str] = []
    highlight = False
    if customer.risk_flag == RiskFlag.blacklist:
        tags.append("黑名单用户")
        highlight = True
    if recent_after_sales >= 3:
        tags.append("高频售后")
        highlight = True
    if rejected_after_sales >= 2:
        tags.append("多次驳回")
        highlight = True
    if same_address_multi_accounts >= 2:
        tags.append("同址多账号")
        highlight = True
    return {
        "recent_after_sales_30d": int(recent_after_sales),
        "rejected_after_sales": int(rejected_after_sales),
        "same_address_multi_accounts": int(same_address_multi_accounts),
        "tags": tags,
        "highlight": highlight,
        "auto_pass": customer.risk_flag in {RiskFlag.normal, RiskFlag.whitelist} and not highlight,
    }


def validate_after_sale_eligibility(order: Order, order_item_id: int) -> OrderItem:
    if order.status not in {OrderStatus.paid, OrderStatus.shipped, OrderStatus.completed, OrderStatus.refunded}:
        raise HTTPException(status_code=400, detail="Current order status does not support after-sale")
    order_item = next((item for item in order.items if item.id == order_item_id), None)
    if order_item is None:
        raise HTTPException(status_code=404, detail="Order item not found")
    return order_item


def generate_after_sale_no() -> str:
    return f"AS-{utcnow().strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:6]}"


def generate_refund_no() -> str:
    return f"RF-{utcnow().strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:6]}"


def choose_return_warehouse(db: Session, order: Order) -> ReturnWarehouse | None:
    warehouses = db.scalars(select(ReturnWarehouse).order_by(ReturnWarehouse.is_default.desc(), ReturnWarehouse.id.asc())).all()
    if not warehouses:
        return None
    address_text = " ".join(
        filter(None, [order.delivery_province, order.delivery_city, order.delivery_district, order.delivery_detail])
    )
    best = None
    best_score = -1
    for warehouse in warehouses:
        score = 0
        if order.delivery_province and order.delivery_province in warehouse.address:
            score += 3
        if order.delivery_city and order.delivery_city in warehouse.address:
            score += 2
        if order.delivery_district and order.delivery_district in warehouse.address:
            score += 1
        if address_text and warehouse.address[:2] in address_text:
            score += 1
        if score > best_score:
            best = warehouse
            best_score = score
    return best or warehouses[0]


def build_return_address_snapshot(warehouse: ReturnWarehouse | None) -> dict | None:
    if warehouse is None:
        return None
    return {
        "warehouse_id": warehouse.id,
        "name": warehouse.name,
        "province_code": warehouse.province_code,
        "city_code": warehouse.city_code,
        "district_code": warehouse.district_code,
        "province": warehouse.province,
        "city": warehouse.city,
        "district": warehouse.district,
        "detail_address": warehouse.detail_address or warehouse.address,
        "address": warehouse.address,
        "contact": warehouse.contact,
        "phone": warehouse.phone,
    }


def mock_logistics_tracks(tracking_no: str, company: str) -> list[dict]:
    normalized = tracking_no.upper()
    signed = normalized.endswith("OK") or normalized.endswith("3")
    now = utcnow()
    tracks = [
        {"time": (now - timedelta(days=2)).isoformat(), "status": "picked_up", "content": f"{company} 已揽件"},
        {"time": (now - timedelta(days=1)).isoformat(), "status": "in_transit", "content": "包裹运输中"},
    ]
    tracks.append(
        {
            "time": now.isoformat(),
            "status": "signed" if signed else "in_transit",
            "content": "仓库已签收" if signed else "包裹已到达分拨中心",
        }
    )
    return tracks


def sync_return_logistics(db: Session, after_sale: AfterSale) -> AfterSale:
    if not after_sale.return_tracking_no or not after_sale.return_logistics_company:
        return after_sale
    if after_sale.return_status == ReturnStatus.signed and after_sale.status in {AfterSaleStatus.checking, AfterSaleStatus.finished}:
        return after_sale
    tracking = query_tracking(after_sale.return_logistics_company, after_sale.return_tracking_no)
    apply_tracking_result(db, after_sale=after_sale, tracking=tracking, operator="system")
    return after_sale


def apply_tracking_result(db: Session, *, after_sale: AfterSale, tracking: LogisticsTrackingResult, operator: str) -> AfterSale:
    after_sale.return_tracks = tracking.tracks
    if tracking.signed:
        after_sale.return_status = ReturnStatus.signed
        if after_sale.status in {AfterSaleStatus.wait_return, AfterSaleStatus.approved, AfterSaleStatus.returned}:
            set_after_sale_status(
                db,
                after_sale,
                status=AfterSaleStatus.checking,
                operator=operator,
                action="signed_to_checking",
                content="系统同步物流签收，进入质检中",
            )
    elif tracking.exception:
        after_sale.return_status = ReturnStatus.exception
        log_after_sale_action(db, after_sale, "tracking_exception", operator, "物流轨迹出现异常，请人工跟进")
    else:
        after_sale.return_status = ReturnStatus.in_transit
    return after_sale


def mock_ocr(url: str) -> dict:
    lowered = url.lower()
    doc_type = "invoice" if "invoice" in lowered else "shipping_label" if "track" in lowered or "waybill" in lowered else "unknown"
    return {"doc_type": doc_type, "authenticity": "likely_true", "matched_keywords": [doc_type]}


def serialize_after_sale_list_item(after_sale: AfterSale, *, admin: bool = False):
    payload = {
        **AfterSaleListItemResponse.model_validate(after_sale).model_dump(),
        "order_no": after_sale.order.order_no if after_sale.order else None,
        "customer_name": after_sale.order.customer_name if after_sale.order else None,
        "customer_account": after_sale.order.customer_account if after_sale.order else None,
        "product_name": after_sale.order_item.product_name if after_sale.order_item else None,
        "sku_image": after_sale.order_item.sku_image if after_sale.order_item else None,
        "delivery_contact": after_sale.order.delivery_contact if after_sale.order else None,
        "delivery_phone": after_sale.order.delivery_phone if after_sale.order else None,
        "delivery_province": after_sale.order.delivery_province if after_sale.order else None,
        "delivery_city": after_sale.order.delivery_city if after_sale.order else None,
        "delivery_district": after_sale.order.delivery_district if after_sale.order else None,
        "delivery_detail": after_sale.order.delivery_detail if after_sale.order else None,
    }
    if admin:
        payload["handler_name"] = after_sale.handler.username if after_sale.handler else None
        return AdminAfterSaleListItemResponse(**payload)
    return AfterSaleListItemResponse(**payload)


def serialize_after_sale_detail(after_sale: AfterSale) -> AfterSaleDetailResponse:
    return AfterSaleDetailResponse(
        **AfterSaleDetailResponse.model_validate(after_sale).model_dump(
            exclude={"order", "order_item", "logs", "evidences", "refund_records", "return_warehouse", "estimated_refund_arrival_text"}
        ),
        order=OrderResponse.model_validate(after_sale.order),
        order_item=OrderItemResponse.model_validate(after_sale.order_item),
        logs=[AfterSaleLogResponse.model_validate(item) for item in after_sale.logs],
        evidences=[AfterSaleEvidenceResponse.model_validate(item) for item in after_sale.evidences],
        refund_records=[RefundRecordResponse.model_validate(item) for item in after_sale.refund_records],
        return_warehouse=ReturnWarehouseResponse.model_validate(after_sale.return_warehouse) if after_sale.return_warehouse else None,
        estimated_refund_arrival_text="预计 1-3 个工作日到账" if after_sale.refund_records else None,
    )


def serialize_after_sale_return_ship_submit(after_sale: AfterSale) -> AfterSaleReturnShipSubmitResponse:
    return AfterSaleReturnShipSubmitResponse.model_validate(after_sale)


def list_after_sales(
    db: Session,
    *,
    customer_id: int | None = None,
    status: AfterSaleStatus | None = None,
    after_sale_type: AfterSaleType | None = None,
    keyword: str | None = None,
    handler_id: int | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    page: int = 1,
    page_size: int = 10,
) -> PaginationResult:
    stmt = build_after_sale_query()
    count_stmt = select(func.count(AfterSale.id))
    filters = []
    if customer_id is not None:
        filters.append(AfterSale.user_id == customer_id)
    if status is not None:
        filters.append(AfterSale.status == status)
    if after_sale_type is not None:
        filters.append(AfterSale.type == after_sale_type)
    if keyword:
        fuzzy = f"%{keyword.strip()}%"
        filters.append(
            or_(
                AfterSale.after_sale_no.ilike(fuzzy),
                AfterSale.reason.ilike(fuzzy),
                Order.order_no.ilike(fuzzy),
                OrderItem.product_name.ilike(fuzzy),
            )
        )
        stmt = stmt.join(AfterSale.order).join(AfterSale.order_item)
        count_stmt = count_stmt.select_from(AfterSale).join(AfterSale.order).join(AfterSale.order_item)
    else:
        count_stmt = count_stmt.select_from(AfterSale)
    if handler_id is not None:
        filters.append(AfterSale.handler_id == handler_id)
    if start_time is not None:
        filters.append(AfterSale.created_at >= ensure_timezone(start_time))
    if end_time is not None:
        filters.append(AfterSale.created_at <= ensure_timezone(end_time))
    if filters:
        stmt = stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)
    total = db.scalar(count_stmt) or 0
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).unique().all()
    return PaginationResult(items=items, total=int(total), page=page, page_size=page_size)


def create_after_sale(
    db: Session,
    *,
    order: Order,
    order_item: OrderItem,
    customer: Customer,
    current_user: User,
    after_sale_type: AfterSaleType,
    reason: str,
    description: str | None,
    images: list[str],
    refund_amount: Decimal | None,
) -> AfterSale:
    existing_open = db.scalar(
        select(AfterSale).where(
            AfterSale.order_item_id == order_item.id,
            AfterSale.status.in_(
                [
                    AfterSaleStatus.applied,
                    AfterSaleStatus.approved,
                    AfterSaleStatus.wait_return,
                    AfterSaleStatus.returned,
                    AfterSaleStatus.checking,
                ]
            ),
        )
    )
    if existing_open is not None:
        raise HTTPException(status_code=409, detail="This order item already has an active after-sale request")

    selected_after_sale_type = ensure_after_sale_type_available(
        db,
        order=order,
        order_item=order_item,
        type_code=after_sale_type.value if isinstance(after_sale_type, AfterSaleType) else str(after_sale_type),
    )
    calculated_refund_amount = refund_amount if refund_amount is not None else Decimal(str(order_item.subtotal))
    risk_summary = assess_risk_profile(db, customer, order)
    after_sale = AfterSale(
        after_sale_no=generate_after_sale_no(),
        order_id=order.id,
        order_item_id=order_item.id,
        user_id=customer.id,
        type=selected_after_sale_type,
        service_type_code=selected_after_sale_type.value,
        reason=reason,
        description=description,
        images=images,
        refund_amount=calculated_refund_amount,
        compensation_amount=Decimal("0"),
        risk_summary=risk_summary,
        tags=risk_summary["tags"],
        is_highlighted=bool(risk_summary["highlight"]),
        trace_id=create_trace_id(generate_after_sale_no()),
    )
    after_sale.trace_id = create_trace_id(after_sale.after_sale_no)
    sync_flow_status(after_sale)
    db.add(after_sale)
    db.flush()
    log_after_sale_action(db, after_sale, "created", customer.name or current_user.username, f"用户提交售后申请：{reason}")
    push_after_sale_message(db, after_sale, "售后申请已创建", f"{after_sale.after_sale_no} 已提交")
    _append_system_note(after_sale, f"受理时效 {AFTER_SALE_WINDOW_DAYS} 天内校验通过")
    record_transaction_trace(
        db,
        after_sale=after_sale,
        branch_name="application_create",
        branch_status="success",
        payload={"reason": reason, "type": selected_after_sale_type.value},
    )
    auto_process_after_sale_application(db, after_sale, current_user=current_user)
    db.commit()
    return get_after_sale_or_404(db, after_sale.id)


def auto_process_after_sale_application(db: Session, after_sale: AfterSale, *, current_user: User | None = None) -> None:
    risk_summary = after_sale.risk_summary or {}
    auto_pass = bool(risk_summary.get("auto_pass"))
    operator = current_user.username if current_user else "system"
    if after_sale.type == AfterSaleType.refund_only and after_sale.refund_amount <= AUTO_APPROVE_REFUND_THRESHOLD and auto_pass:
        after_sale.handler_note = "系统风控通过，自动同意退款"
        set_after_sale_status(
            db,
            after_sale,
            status=AfterSaleStatus.approved,
            operator="system",
            action="auto_approved",
            content="风控通过且金额低于阈值，系统自动审核通过",
        )
        execute_refund(db, after_sale, operator="system", remark="自动退款")
        return
    if auto_pass and after_sale.type in {AfterSaleType.return_refund, AfterSaleType.exchange, AfterSaleType.reship, AfterSaleType.repair}:
        warehouse = choose_return_warehouse(db, after_sale.order)
        if warehouse is not None:
            snapshot, token = build_signed_return_snapshot(warehouse, after_sale_no=after_sale.after_sale_no)
            after_sale.return_warehouse = warehouse
            after_sale.return_address_snapshot = snapshot
            after_sale.return_address_token = token
            after_sale.handler_note = "系统已分配退货仓，待用户回传物流"
            set_after_sale_status(
                db,
                after_sale,
                status=AfterSaleStatus.wait_return,
                operator="system",
                action="auto_assign_warehouse",
                content="风控通过，系统自动分配退货仓并等待用户寄回",
            )
            return
        _append_system_note(after_sale, "系统未匹配到退货仓，转人工审核")
    _append_system_note(after_sale, "命中风控规则，等待人工审核")
    log_after_sale_action(db, after_sale, "risk_flagged", operator, "系统风控标记，转人工审核")


def audit_after_sale(
    db: Session,
    *,
    after_sale: AfterSale,
    admin_user: User,
    approved: bool,
    handler_note: str | None = None,
    reject_reason: str | None = None,
    return_warehouse_id: int | None = None,
    compensation_amount: Decimal | None = None,
    coupon_template_id: int | None = None,
) -> AfterSale:
    if after_sale.status not in {AfterSaleStatus.applied, AfterSaleStatus.approved, AfterSaleStatus.wait_return}:
        raise HTTPException(status_code=400, detail="Current after-sale status cannot be audited")

    after_sale.handler = admin_user
    if handler_note:
        after_sale.handler_note = handler_note
    if compensation_amount is not None:
        after_sale.compensation_amount = compensation_amount
    if coupon_template_id is not None:
        template = db.get(CouponTemplate, coupon_template_id)
        if template is None:
            raise HTTPException(status_code=404, detail="Coupon template not found")
        after_sale.coupon_template = template
    if return_warehouse_id is not None:
        warehouse = db.get(ReturnWarehouse, return_warehouse_id)
        if warehouse is None:
            raise HTTPException(status_code=404, detail="Return warehouse not found")
        after_sale.return_warehouse = warehouse
        snapshot, token = build_signed_return_snapshot(warehouse, after_sale_no=after_sale.after_sale_no)
        after_sale.return_address_snapshot = snapshot
        after_sale.return_address_token = token

    if not approved:
        set_after_sale_status(
            db,
            after_sale,
            status=AfterSaleStatus.rejected,
            operator=admin_user.username,
            action="audit_reject",
            content=reject_reason or "审核拒绝",
        )
        db.commit()
        return get_after_sale_or_404(db, after_sale.id)

    if after_sale.type in {AfterSaleType.return_refund, AfterSaleType.exchange, AfterSaleType.repair}:
        if after_sale.return_warehouse is None:
            warehouse = choose_return_warehouse(db, after_sale.order)
            if warehouse is None:
                raise HTTPException(status_code=400, detail="R1001: Return warehouse is not configured")
            after_sale.return_warehouse = warehouse
            snapshot, token = build_signed_return_snapshot(warehouse, after_sale_no=after_sale.after_sale_no)
            after_sale.return_address_snapshot = snapshot
            after_sale.return_address_token = token
        set_after_sale_status(
            db,
            after_sale,
            status=AfterSaleStatus.wait_return,
            operator=admin_user.username,
            action="audit_pass",
            content="审核通过，等待用户寄回商品",
        )
    elif after_sale.type == AfterSaleType.refund_only:
        set_after_sale_status(
            db,
            after_sale,
            status=AfterSaleStatus.approved,
            operator=admin_user.username,
            action="audit_pass",
            content="审核通过，待退款执行",
        )
    else:
        set_after_sale_status(
            db,
            after_sale,
            status=AfterSaleStatus.approved,
            operator=admin_user.username,
            action="audit_pass",
            content="审核通过，进入后续自动处理",
        )
        if after_sale.type in {AfterSaleType.compensation, AfterSaleType.price_guarantee}:
            finalize_after_sale(db, after_sale, operator=admin_user.username)
    db.commit()
    return get_after_sale_or_404(db, after_sale.id)


def submit_return_shipping(
    db: Session,
    *,
    after_sale: AfterSale,
    company: str,
    tracking_no: str,
    return_address_token: str,
    operator: str,
) -> AfterSale:
    if after_sale.status not in {AfterSaleStatus.wait_return, AfterSaleStatus.approved}:
        raise HTTPException(status_code=400, detail="Current after-sale does not accept return shipping info")
    verify_return_snapshot_token(after_sale, return_address_token)
    validation = validate_logistics_waybill(company, tracking_no)
    if not validation.valid:
        raise HTTPException(status_code=400, detail=validation.message)
    previous_flow_status = after_sale.flow_status
    next_status = AfterSaleStatus.returned
    next_flow_status = FLOW_STATUS_BY_STATUS[next_status.value]
    validate_flow_transition(previous_flow_status, next_flow_status)
    next_status_version = after_sale.status_version + 1
    content = f"用户提交退货物流：{company} {validation.tracking_no}"
    result = db.execute(
        update(AfterSale)
        .where(
            AfterSale.id == after_sale.id,
            AfterSale.status_version == after_sale.status_version,
            AfterSale.status.in_([AfterSaleStatus.wait_return, AfterSaleStatus.approved]),
        )
        .values(
            return_logistics_company=company,
            return_tracking_no=validation.tracking_no,
            return_status=ReturnStatus.in_transit,
            inspection_status="pending",
            inspection_tracking_no=validation.tracking_no,
            status=next_status,
            flow_status=next_flow_status,
            status_version=next_status_version,
            updated_at=func.now(),
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        raise HTTPException(status_code=409, detail="After-sale status changed, please refresh and retry")
    enqueue_after_sale_status_side_effects(
        db,
        after_sale=after_sale,
        previous_flow_status=previous_flow_status,
        next_flow_status=next_flow_status,
        next_status=next_status,
        next_status_version=next_status_version,
        operator=operator,
        action="submit_return_ship",
        content=content,
    )
    db.commit()
    dispatch_after_sale_pipeline(after_sale.id, pipeline="return_shipping", operator="system")
    db.expire(after_sale)
    return get_after_sale_write_or_404(db, after_sale.id)


def add_evidence(
    db: Session,
    *,
    after_sale: AfterSale,
    evidence_type: AfterSaleEvidenceType,
    url: str,
    operator: str,
) -> AfterSale:
    evidence = AfterSaleEvidence(
        after_sale_id=after_sale.id,
        type=evidence_type,
        url=url,
        ocr_result=mock_ocr(url) if evidence_type == AfterSaleEvidenceType.image else None,
    )
    db.add(evidence)
    log_after_sale_action(db, after_sale, "add_evidence", operator, "追加举证材料")
    db.commit()
    return get_after_sale_or_404(db, after_sale.id)


def cancel_after_sale(db: Session, *, after_sale: AfterSale, operator: str, reason: str | None = None) -> AfterSale:
    if after_sale.status in {AfterSaleStatus.finished, AfterSaleStatus.closed, AfterSaleStatus.rejected}:
        raise HTTPException(status_code=400, detail="Current after-sale cannot be cancelled")
    set_after_sale_status(
        db,
        after_sale,
        status=AfterSaleStatus.closed,
        operator=operator,
        action="cancel",
        content=reason or "用户取消售后",
    )
    db.commit()
    return get_after_sale_or_404(db, after_sale.id)


def close_after_sale(db: Session, *, after_sale: AfterSale, operator: str, reason: str | None = None) -> AfterSale:
    if after_sale.status == AfterSaleStatus.finished:
        raise HTTPException(status_code=400, detail="Finished after-sale cannot be closed")
    set_after_sale_status(
        db,
        after_sale,
        status=AfterSaleStatus.closed,
        operator=operator,
        action="force_close",
        content=reason or "管理员强制关闭",
    )
    db.commit()
    return get_after_sale_or_404(db, after_sale.id)


def restock_order_item(db: Session, order_item: OrderItem) -> None:
    product = db.get(Product, order_item.product_id)
    if product is not None:
        product.stock += order_item.quantity
    if order_item.sku_id is not None:
        sku = db.get(ProductSku, order_item.sku_id)
        if sku is not None:
            sku.stock += order_item.quantity


def deduct_exchange_stock(db: Session, order_item: OrderItem, exchange_sku_id: int | None = None) -> ProductSku | None:
    sku_id = exchange_sku_id or order_item.sku_id
    if sku_id is None:
        return None
    sku = db.get(ProductSku, sku_id)
    if sku is None:
        raise HTTPException(status_code=404, detail="Exchange SKU not found")
    if sku.stock < order_item.quantity:
        raise HTTPException(status_code=400, detail="Insufficient inventory for exchange/reship")
    sku.stock -= order_item.quantity
    product = db.get(Product, sku.product_id)
    if product is not None:
        product.stock = max(product.stock - order_item.quantity, 0)
    return sku


def create_reship_order(
    db: Session,
    *,
    after_sale: AfterSale,
    operator: str,
    exchange_sku_id: int | None = None,
    logistics_company_id: int | None = None,
    ship_address_id: int | None = None,
    tracking_number: str | None = None,
) -> Order:
    source_order = after_sale.order
    source_item = after_sale.order_item
    target_sku = deduct_exchange_stock(db, source_item, exchange_sku_id)
    target_product = db.get(Product, target_sku.product_id) if target_sku is not None else db.get(Product, source_item.product_id)
    order_item = OrderItem(
        product_id=target_product.id if target_product else source_item.product_id,
        sku_id=target_sku.id if target_sku is not None else source_item.sku_id,
        product_name=target_product.name if target_product else source_item.product_name,
        sku_code=target_sku.sku_code if target_sku is not None else source_item.sku_code,
        sku_image=(target_sku.image if target_sku is not None else source_item.sku_image),
        sku_specs=source_item.sku_specs,
        unit_price=Decimal("0"),
        quantity=source_item.quantity,
        subtotal=Decimal("0"),
    )
    new_order = Order(
        order_no=f"EX-{utcnow().strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:6]}",
        customer_id=source_order.customer_id,
        user_id=source_order.user_id,
        status=OrderStatus.shipped if tracking_number else OrderStatus.paid,
        payment_status=PaymentStatus.success,
        shipping_status=ShippingStatus.shipped if tracking_number else ShippingStatus.unshipped,
        total_amount=Decimal("0"),
        freight_amount=Decimal("0"),
        discount_amount=Decimal("0"),
        payable_amount=Decimal("0"),
        remark=f"售后{after_sale.after_sale_no} 自动生成补发/换货单",
        delivery_contact=source_order.delivery_contact,
        delivery_phone=source_order.delivery_phone,
        delivery_province=source_order.delivery_province,
        delivery_city=source_order.delivery_city,
        delivery_district=source_order.delivery_district,
        delivery_detail=source_order.delivery_detail,
        items=[order_item],
    )
    if logistics_company_id is not None:
        company = db.get(LogisticsCompany, logistics_company_id)
        if company is not None:
            new_order.logistics_company = company
    if ship_address_id is not None:
        ship_address = db.get(ShipAddress, ship_address_id)
        if ship_address is not None:
            new_order.ship_address = ship_address
    if tracking_number:
        new_order.tracking_number = tracking_number
        new_order.shipped_at = utcnow()
    db.add(new_order)
    db.flush()
    after_sale.exchange_order_id = new_order.id
    after_sale.exchange_tracking_no = tracking_number
    log_after_sale_action(db, after_sale, "create_reship_order", operator, f"生成补发/换货单 {new_order.order_no}")
    return new_order


def _schedule_refund_retry(refund_record: RefundRecord, error_message: str) -> None:
    refund_record.status = RefundRecordStatus.failed
    refund_record.retry_count += 1
    refund_record.last_error = error_message
    if refund_record.retry_count < refund_record.max_retry_count:
        refund_record.next_retry_at = utcnow() + timedelta(seconds=settings.refund_retry_backoff_seconds)
    else:
        refund_record.next_retry_at = None


def execute_refund(db: Session, after_sale: AfterSale, *, operator: str, remark: str | None = None, amount: Decimal | None = None) -> RefundRecord:
    if after_sale.order.payment_status != PaymentStatus.success:
        raise HTTPException(status_code=400, detail="Original order is not successfully paid")
    payment = db.scalar(
        select(Payment)
        .where(Payment.order_id == after_sale.order_id, Payment.status == PaymentStatus.success)
        .order_by(Payment.id.desc())
    )
    if payment is None or not payment.transaction_id:
        raise HTTPException(status_code=400, detail="Payment transaction is missing")
    refund_amount = amount or Decimal(str(after_sale.refund_amount))
    existing_record = db.scalar(
        select(RefundRecord)
        .where(RefundRecord.after_sale_id == after_sale.id, RefundRecord.order_id == after_sale.order_id)
        .order_by(RefundRecord.id.desc())
    )
    if existing_record is not None and existing_record.status in {RefundRecordStatus.pending, RefundRecordStatus.success}:
        return existing_record
    refund_record = RefundRecord(
        after_sale_id=after_sale.id,
        order_id=after_sale.order_id,
        payment_id=payment.id,
        channel=payment.channel,
        refund_no=generate_refund_snowflake(after_sale.after_sale_no, after_sale.order_id),
        amount=refund_amount,
        status=RefundRecordStatus.pending,
        finance_payload=None,
        remark=remark,
        max_retry_count=settings.refund_retry_max_attempts,
    )
    db.add(refund_record)
    db.flush()
    gateway = get_payment_gateway(payment.channel, db)
    try:
        finance_payload = gateway.refund(payment, refund_amount)
    except Exception as exc:
        _schedule_refund_retry(refund_record, str(exc))
        log_after_sale_action(db, after_sale, "refund_failed", operator, f"退款执行失败：{exc}")
        record_transaction_trace(
            db,
            after_sale=after_sale,
            branch_name="refund",
            branch_status="failed",
            payload={"amount": str(refund_amount)},
            rollback_log=str(exc),
        )
        db.commit()
        raise HTTPException(status_code=502, detail=f"Refund gateway failed: {exc}") from exc

    refund_record.status = RefundRecordStatus.success
    refund_record.finance_payload = finance_payload
    refund_record.refunded_at = utcnow()
    refund_record.next_retry_at = None
    payment.status = PaymentStatus.refund
    after_sale.order.payment_status = PaymentStatus.refund
    after_sale.order.status = OrderStatus.refunded
    after_sale.order.refunded_at = utcnow()
    log_after_sale_action(db, after_sale, "refund", operator, f"执行退款 {refund_amount}")
    record_transaction_trace(
        db,
        after_sale=after_sale,
        branch_name="refund",
        branch_status="success",
        payload={"amount": str(refund_amount), "refund_no": refund_record.refund_no},
    )
    return refund_record


def retry_failed_refund(db: Session, refund_record: RefundRecord, *, operator: str = "system") -> RefundRecord:
    if refund_record.status != RefundRecordStatus.failed:
        return refund_record
    after_sale = get_after_sale_or_404(db, refund_record.after_sale_id)
    payment = refund_record.payment or db.get(Payment, refund_record.payment_id) if refund_record.payment_id else None
    if payment is None:
        refund_record.last_error = "关联支付记录不存在"
        refund_record.next_retry_at = None
        return refund_record
    gateway = get_payment_gateway(payment.channel, db)
    try:
        finance_payload = gateway.refund(payment, Decimal(str(refund_record.amount)))
    except Exception as exc:
        _schedule_refund_retry(refund_record, str(exc))
        log_after_sale_action(db, after_sale, "refund_retry_failed", operator, f"退款重试失败：{exc}")
        return refund_record

    refund_record.status = RefundRecordStatus.success
    refund_record.finance_payload = finance_payload
    refund_record.refunded_at = utcnow()
    refund_record.last_error = None
    refund_record.next_retry_at = None
    payment.status = PaymentStatus.refund
    after_sale.order.payment_status = PaymentStatus.refund
    after_sale.order.status = OrderStatus.refunded
    after_sale.order.refunded_at = utcnow()
    log_after_sale_action(db, after_sale, "refund_retry_success", operator, "退款补偿重试成功")
    return refund_record


def issue_compensation_coupon(db: Session, after_sale: AfterSale, *, operator: str) -> None:
    if after_sale.coupon_template_id is None:
        return
    issue_coupon_instances(
        db,
        template_id=after_sale.coupon_template_id,
        customer_ids=[after_sale.user_id],
        quantity_per_user=1,
    )
    log_after_sale_action(db, after_sale, "issue_coupon", operator, "已发放补偿券")


def needs_post_finish_side_effects(after_sale: AfterSale) -> bool:
    if after_sale.type == AfterSaleType.return_refund:
        return True
    if after_sale.type == AfterSaleType.compensation:
        return after_sale.coupon_template_id is not None
    if after_sale.type in {AfterSaleType.exchange, AfterSaleType.reship}:
        return after_sale.exchange_order_id is None
    if after_sale.type == AfterSaleType.repair:
        return True
    return False


def run_post_finish_side_effects(db: Session, after_sale: AfterSale, *, operator: str) -> AfterSale:
    existing_trace = db.scalar(
        select(AfterSaleTransactionTrace.id).where(
            AfterSaleTransactionTrace.after_sale_id == after_sale.id,
            AfterSaleTransactionTrace.branch_name == "finalize_side_effects",
            AfterSaleTransactionTrace.branch_status == "success",
        )
    )
    if existing_trace is not None:
        return after_sale
    if after_sale.type == AfterSaleType.return_refund:
        restock_order_item(db, after_sale.order_item)
    elif after_sale.type == AfterSaleType.compensation:
        issue_compensation_coupon(db, after_sale, operator=operator)
    elif after_sale.type in {AfterSaleType.exchange, AfterSaleType.reship}:
        if after_sale.type == AfterSaleType.exchange:
            restock_order_item(db, after_sale.order_item)
        if after_sale.exchange_order_id is None:
            create_reship_order(db, after_sale=after_sale, operator=operator)
    elif after_sale.type == AfterSaleType.repair:
        log_after_sale_action(db, after_sale, "repair_complete", operator, "维修完成")
    record_transaction_trace(
        db,
        after_sale=after_sale,
        branch_name="finalize_side_effects",
        branch_status="success",
        payload={"type": after_sale.type.value},
    )
    return after_sale


def finalize_after_sale(db: Session, after_sale: AfterSale, *, operator: str, defer_post_finish_side_effects: bool = False) -> AfterSale:
    if after_sale.type in {AfterSaleType.return_refund, AfterSaleType.refund_only, AfterSaleType.price_guarantee}:
        if not after_sale.refund_records:
            execute_refund(db, after_sale, operator=operator)
    set_after_sale_status(
        db,
        after_sale,
        status=AfterSaleStatus.finished,
        operator=operator,
        action="finish",
        content="售后流程已完成",
        finished=True,
    )
    if after_sale.inspection_status in {None, "pending"}:
        after_sale.inspection_status = "passed"
        after_sale.inspection_operator = operator
        after_sale.inspection_completed_at = utcnow()
    if not defer_post_finish_side_effects and needs_post_finish_side_effects(after_sale):
        run_post_finish_side_effects(db, after_sale, operator=operator)
    db.flush()
    return after_sale


def reship_after_sale(
    db: Session,
    *,
    after_sale: AfterSale,
    operator: str,
    logistics_company_id: int | None = None,
    ship_address_id: int | None = None,
    tracking_number: str | None = None,
    exchange_sku_id: int | None = None,
) -> AfterSale:
    if after_sale.type not in {AfterSaleType.exchange, AfterSaleType.reship}:
        raise HTTPException(status_code=400, detail="Current after-sale type does not support reship")
    create_reship_order(
        db,
        after_sale=after_sale,
        operator=operator,
        exchange_sku_id=exchange_sku_id,
        logistics_company_id=logistics_company_id,
        ship_address_id=ship_address_id,
        tracking_number=tracking_number,
    )
    set_after_sale_status(
        db,
        after_sale,
        status=AfterSaleStatus.finished,
        operator=operator,
        action="reship_finish",
        content="补发/换货出库完成",
        finished=True,
    )
    db.commit()
    return get_after_sale_or_404(db, after_sale.id)


def inspect_after_sale(
    db: Session,
    *,
    after_sale: AfterSale,
    payload: AdminAfterSaleQualityInspectRequest,
    operator: str,
) -> AfterSale:
    if after_sale.status not in {AfterSaleStatus.returned, AfterSaleStatus.checking, AfterSaleStatus.wait_return, AfterSaleStatus.approved}:
        raise HTTPException(status_code=400, detail="Current after-sale is not ready for inspection")
    if contains_sensitive_words(payload.reject_reason) or contains_sensitive_words(payload.note):
        after_sale.inspection_sensitive_hit = True
        raise HTTPException(status_code=400, detail="驳回原因或备注包含敏感词，请调整后重试")
    after_sale.inspection_tracking_no = payload.tracking_no or after_sale.return_tracking_no
    after_sale.inspection_photos = payload.package_photos
    after_sale.inspection_note = payload.note
    after_sale.inspection_reject_reason = payload.reject_reason
    after_sale.inspection_operator = operator
    after_sale.inspection_completed_at = utcnow()
    if not payload.passed:
        after_sale.inspection_status = "rejected"
        set_after_sale_status(
            db,
            after_sale,
            status=AfterSaleStatus.rejected,
            operator=operator,
            action="quality_reject",
            content=payload.reject_reason or "质检驳回",
        )
        db.commit()
        return get_after_sale_or_404(db, after_sale.id)

    after_sale.inspection_status = "passed"
    if after_sale.status != AfterSaleStatus.checking:
        set_after_sale_status(
            db,
            after_sale,
            status=AfterSaleStatus.checking,
            operator=operator,
            action="quality_pass_enter_checking",
            content="质检通过，进入退款/履约处理",
        )
    if payload.refund_amount is not None:
        after_sale.refund_amount = payload.refund_amount
    db.commit()
    dispatch_after_sale_pipeline(
        after_sale.id,
        pipeline="finalize",
        operator=operator,
        refund_amount=str(payload.refund_amount) if payload.refund_amount is not None else None,
    )
    db.expire_all()
    return get_after_sale_or_404(db, after_sale.id)


def remind_overtime_returns(db: Session) -> list[AfterSale]:
    deadline = utcnow() - timedelta(days=RETURN_TIMEOUT_DAYS)
    overdue = db.scalars(
        build_after_sale_query().where(
            AfterSale.status == AfterSaleStatus.wait_return,
            AfterSale.updated_at <= deadline,
        )
    ).unique().all()
    for item in overdue:
        _append_system_note(item, "超时未提交退货物流，已提醒客服")
        log_after_sale_action(db, item, "timeout_alert", "system", "超过 N 天未提交退货物流，已提醒客服")
    db.commit()
    return overdue


def render_return_label_html(after_sale: AfterSale) -> str:
    snapshot = after_sale.return_address_snapshot or {}
    return f"""
    <html>
      <head><meta charset="utf-8"><title>退货面单预览</title></head>
      <body style="font-family: Arial, sans-serif; padding: 24px;">
        <h2>退货快递面单</h2>
        <p>售后单号：{after_sale.after_sale_no}</p>
        <p>退货仓：{snapshot.get("name", "-")}</p>
        <p>收件信息：{snapshot.get("contact", "-")} {snapshot.get("phone", "-")}</p>
        <p>仓库地址：{snapshot.get("address", "-")}</p>
        <p>退货物流：{after_sale.return_logistics_company or "-"}</p>
        <p>退货单号：{after_sale.return_tracking_no or "-"}</p>
      </body>
    </html>
    """.strip()


def export_after_sales_csv(items: list[AfterSale]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["售后单号", "订单号", "商品", "类型", "状态", "申请原因", "退款金额", "处理人", "创建时间"])
    for item in items:
        writer.writerow(
            [
                item.after_sale_no,
                item.order.order_no if item.order else "",
                item.order_item.product_name if item.order_item else "",
                item.type.value,
                item.status.value,
                item.reason,
                str(item.refund_amount),
                item.handler.username if item.handler else "",
                item.created_at.isoformat(),
            ]
        )
    return buffer.getvalue()

def build_dashboard(
    db: Session,
    *,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    status: AfterSaleStatus | None = None,
    after_sale_type: AfterSaleType | None = None,
    handler_id: int | None = None,
) -> AfterSaleDashboardResponse:
    dashboard_filters = []
    if start_time is not None:
        dashboard_filters.append(AfterSale.created_at >= ensure_timezone(start_time))
    if end_time is not None:
        dashboard_filters.append(AfterSale.created_at <= ensure_timezone(end_time))
    if status is not None:
        dashboard_filters.append(AfterSale.status == status)
    if after_sale_type is not None:
        dashboard_filters.append(AfterSale.type == after_sale_type)
    if handler_id is not None:
        dashboard_filters.append(AfterSale.handler_id == handler_id)
    reason_distribution = [
        {"reason": reason, "count": count}
        for reason, count in db.execute(
            select(AfterSale.reason, func.count(AfterSale.id))
            .where(*dashboard_filters)
            .group_by(AfterSale.reason)
            .order_by(func.count(AfterSale.id).desc())
            .limit(8)
        ).all()
    ]
    trend_predicates = list(dashboard_filters)
    if start_time is None and end_time is None:
        trend_predicates.append(AfterSale.created_at >= utcnow() - timedelta(days=7))
    trend_rows = db.execute(
        select(
            func.date(AfterSale.created_at).label("date"),
            func.count(AfterSale.id).label("count"),
        )
        .where(*trend_predicates)
        .group_by(func.date(AfterSale.created_at))
        .order_by(func.date(AfterSale.created_at))
    ).all()
    return_rate_trend = [{"date": str(row.date), "count": int(row.count)} for row in trend_rows]
    refund_efficiency = [
        {
            "status": status.value if hasattr(status, "value") else str(status),
            "count": int(count),
        }
        for status, count in db.execute(
            select(AfterSale.status, func.count(AfterSale.id)).where(*dashboard_filters).group_by(AfterSale.status)
        ).all()
    ]
    staff_rankings = [
        {"handler_id": handler_id, "handler_name": name or "未分配", "count": int(count)}
        for handler_id, name, count in db.execute(
            select(AfterSale.handler_id, User.username, func.count(AfterSale.id))
            .select_from(AfterSale)
            .join(User, User.id == AfterSale.handler_id, isouter=True)
            .where(*dashboard_filters)
            .group_by(AfterSale.handler_id, User.username)
            .order_by(func.count(AfterSale.id).desc())
            .limit(10)
        ).all()
    ]
    total_count = db.scalar(select(func.count(AfterSale.id)).where(*dashboard_filters)) or 0
    finished_count = db.scalar(
        select(func.count(AfterSale.id)).where(*dashboard_filters, AfterSale.status == AfterSaleStatus.finished)
    ) or 0
    highlighted_count = db.scalar(
        select(func.count(AfterSale.id)).where(*dashboard_filters, AfterSale.is_highlighted.is_(True))
    ) or 0
    pending_count = db.scalar(
        select(func.count(AfterSale.id)).where(
            *dashboard_filters,
            AfterSale.status.in_([AfterSaleStatus.applied, AfterSaleStatus.wait_return, AfterSaleStatus.checking]),
        )
    ) or 0
    query_pairs: dict[str, str] = {}
    if start_time is not None:
        query_pairs["start_time"] = ensure_timezone(start_time).isoformat()
    if end_time is not None:
        query_pairs["end_time"] = ensure_timezone(end_time).isoformat()
    if status is not None:
        query_pairs["status"] = status.value
    if after_sale_type is not None:
        query_pairs["type"] = after_sale_type.value
    if handler_id is not None:
        query_pairs["handler_id"] = str(handler_id)
    summary = [
        AfterSaleDashboardMetric(label="售后总量", value=int(total_count)),
        AfterSaleDashboardMetric(label="待处理", value=int(pending_count)),
        AfterSaleDashboardMetric(label="已完成", value=int(finished_count)),
        AfterSaleDashboardMetric(label="异常高亮", value=int(highlighted_count)),
    ]
    return AfterSaleDashboardResponse(
        reason_distribution=reason_distribution,
        return_rate_trend=return_rate_trend,
        refund_efficiency=refund_efficiency,
        staff_rankings=staff_rankings,
        summary=summary,
        export_url=f"/api/admin/after-sales?export_csv=true&{urlencode(query_pairs)}" if query_pairs else "/api/admin/after-sales?export_csv=true",
    )
