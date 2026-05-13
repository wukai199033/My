from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.api.deps import get_current_active_basic_user, get_current_active_user, get_db, require_admin_user, require_permission
from app.api.v1.cart import resolve_customer_for_user, resolve_customer_id_for_user
from app.models.entities import AfterSaleStatus, AfterSaleTransactionTrace, AfterSaleType, AfterSaleTypeConfig, Order, ReturnWarehouse, User
from app.schemas.after_sale import (
    AdminAfterSaleAuditRequest,
    AdminAfterSaleBatchAuditRequest,
    AdminAfterSaleCloseRequest,
    AdminAfterSaleQualityInspectRequest,
    AdminAfterSalePageResponse,
    AdminRefundExecuteRequest,
    AdminReshipRequest,
    AfterSaleCancelRequest,
    AfterSaleCreateRequest,
    AfterSaleDashboardResponse,
    AfterSaleDetailResponse,
    AfterSaleEvidenceCreateRequest,
    AfterSaleMetaResponse,
    AfterSalePageResponse,
    AfterSaleReturnShipSubmitResponse,
    AfterSaleTransactionTraceListQuery,
    AfterSaleTransactionTraceResponse,
    AfterSaleTypeConfigCreateRequest,
    AfterSaleTypeConfigResponse,
    AfterSaleTypeConfigUpdateRequest,
    ReturnShipSubmitRequest,
    LogisticsValidationResponse,
    ReturnWarehouseResponse,
)
from app.schemas.pagination import PaginatedResponse
from app.services.after_sales import (
    DEFAULT_AFTER_SALE_REASONS,
    add_evidence,
    audit_after_sale,
    build_dashboard,
    cancel_after_sale,
    choose_return_warehouse,
    close_after_sale,
    create_after_sale,
    execute_refund,
    export_after_sales_csv,
    finalize_after_sale,
    get_after_sale_or_404,
    get_customer_after_sale_or_404,
    get_customer_after_sale_write_or_404,
    get_after_sale_write_or_404,
    inspect_after_sale,
    list_after_sales,
    render_return_label_html,
    reship_after_sale,
    serialize_after_sale_detail,
    serialize_after_sale_list_item,
    serialize_after_sale_return_ship_submit,
    submit_return_shipping,
    sync_return_logistics,
    validate_after_sale_eligibility,
)
from app.services.after_sale_async import dispatch_after_sale_pipeline
from app.services.after_sale_enterprise import (
    ensure_idempotency,
    invalidate_after_sale_type_cache,
    list_after_sale_type_configs_cached,
    refresh_after_sale_type_cache,
    resolve_after_sale_eligibility,
    validate_logistics_waybill,
)

router = APIRouter(prefix="/after-sales", tags=["after-sales"])
admin_router = APIRouter(prefix="/admin/after-sales", tags=["admin-after-sales"])


def _build_order_query(order_id: int):
    return (
        select(Order)
        .options(
            joinedload(Order.customer),
            joinedload(Order.logistics_company),
            joinedload(Order.ship_address),
            selectinload(Order.items),
        )
        .where(Order.id == order_id)
    )


def _ensure_write_idempotency(request: Request, scope: str) -> None:
    ensure_idempotency(request.headers.get("X-Idempotency-Key"), namespace=scope)


@router.get("/meta", response_model=AfterSaleMetaResponse)
def get_after_sale_meta(
    order_id: int | None = Query(default=None),
    order_item_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_active_basic_user),
    db: Session = Depends(get_db),
) -> AfterSaleMetaResponse:
    eligibility = None
    if order_id and order_item_id:
        customer_id = resolve_customer_id_for_user(db, current_user)
        order = db.scalar(_build_order_query(order_id).where(Order.customer_id == customer_id))
        if order is not None:
            order_item = validate_after_sale_eligibility(order, order_item_id)
            eligibility = resolve_after_sale_eligibility(db, order=order, order_item=order_item)
    return AfterSaleMetaResponse(reason_options=DEFAULT_AFTER_SALE_REASONS, eligibility=eligibility)


@router.post("/logistics/validate", response_model=LogisticsValidationResponse, summary="Validate return waybill")
def validate_after_sale_logistics(company: str, tracking_no: str) -> LogisticsValidationResponse:
    return validate_logistics_waybill(company, tracking_no)


@router.post("", response_model=AfterSaleDetailResponse, summary="Submit after-sale application")
def create_after_sale_request(
    payload: AfterSaleCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_active_basic_user),
    db: Session = Depends(get_db),
) -> AfterSaleDetailResponse:
    _ensure_write_idempotency(request, "after-sale:create")
    customer = resolve_customer_for_user(db, current_user)
    order = db.scalar(_build_order_query(payload.order_id).where(Order.customer_id == customer.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    order_item = validate_after_sale_eligibility(order, payload.order_item_id)
    after_sale = create_after_sale(
        db,
        order=order,
        order_item=order_item,
        customer=customer,
        current_user=current_user,
        after_sale_type=payload.type,
        reason=payload.reason,
        description=payload.description,
        images=payload.images,
        refund_amount=payload.refund_amount,
    )
    return serialize_after_sale_detail(after_sale)


@router.get("", response_model=AfterSalePageResponse, summary="List my after-sales")
def list_my_after_sales(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    status: AfterSaleStatus | None = None,
    type: AfterSaleType | None = Query(default=None),
    handler_id: int | None = Query(default=None),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    current_user: User = Depends(get_current_active_basic_user),
    db: Session = Depends(get_db),
) -> AfterSalePageResponse:
    customer_id = resolve_customer_id_for_user(db, current_user)
    result = list_after_sales(
        db,
        customer_id=customer_id,
        status=status,
        after_sale_type=type,
        handler_id=handler_id,
        start_time=start_time,
        end_time=end_time,
        page=page,
        page_size=page_size,
    )
    return AfterSalePageResponse(
        items=[serialize_after_sale_list_item(item) for item in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
    )


@router.get("/{after_sale_id:int}", response_model=AfterSaleDetailResponse, summary="Get after-sale detail")
def get_my_after_sale_detail(
    after_sale_id: int,
    current_user: User = Depends(get_current_active_basic_user),
    db: Session = Depends(get_db),
) -> AfterSaleDetailResponse:
    customer_id = resolve_customer_id_for_user(db, current_user)
    after_sale = get_customer_after_sale_write_or_404(db, after_sale_id, customer_id)
    if after_sale.return_tracking_no and after_sale.return_logistics_company:
        dispatch_after_sale_pipeline(after_sale.id, pipeline="return_shipping", operator="system")
    return serialize_after_sale_detail(get_customer_after_sale_or_404(db, after_sale_id, customer_id))


@router.put("/{after_sale_id:int}/return-ship", response_model=AfterSaleReturnShipSubmitResponse, summary="Submit return shipping info")
def submit_my_return_shipping(
    after_sale_id: int,
    payload: ReturnShipSubmitRequest,
    request: Request,
    current_user: User = Depends(get_current_active_basic_user),
    db: Session = Depends(get_db),
) -> AfterSaleReturnShipSubmitResponse:
    _ensure_write_idempotency(request, "after-sale:return-ship")
    customer_id = resolve_customer_id_for_user(db, current_user)
    after_sale = get_customer_after_sale_write_or_404(db, after_sale_id, customer_id)
    return serialize_after_sale_return_ship_submit(
        submit_return_shipping(
            db,
            after_sale=after_sale,
            company=payload.return_logistics_company,
            tracking_no=payload.return_tracking_no,
            return_address_token=payload.return_address_token,
            operator=current_user.username,
        )
    )


@router.post("/{after_sale_id:int}/evidence", response_model=AfterSaleDetailResponse, summary="Upload evidence")
def upload_after_sale_evidence(
    after_sale_id: int,
    payload: AfterSaleEvidenceCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_active_basic_user),
    db: Session = Depends(get_db),
) -> AfterSaleDetailResponse:
    _ensure_write_idempotency(request, "after-sale:evidence")
    customer_id = resolve_customer_id_for_user(db, current_user)
    after_sale = get_customer_after_sale_or_404(db, after_sale_id, customer_id)
    return serialize_after_sale_detail(
        add_evidence(db, after_sale=after_sale, evidence_type=payload.type, url=payload.url, operator=current_user.username)
    )


@router.post("/{after_sale_id:int}/cancel", response_model=AfterSaleDetailResponse, summary="Cancel after-sale")
def cancel_my_after_sale(
    after_sale_id: int,
    payload: AfterSaleCancelRequest,
    request: Request,
    current_user: User = Depends(get_current_active_basic_user),
    db: Session = Depends(get_db),
) -> AfterSaleDetailResponse:
    _ensure_write_idempotency(request, "after-sale:cancel")
    customer_id = resolve_customer_id_for_user(db, current_user)
    after_sale = get_customer_after_sale_or_404(db, after_sale_id, customer_id)
    return serialize_after_sale_detail(cancel_after_sale(db, after_sale=after_sale, operator=current_user.username, reason=payload.reason))


@admin_router.get("/meta")
def get_admin_after_sale_meta(_: User = Depends(require_admin_user), db: Session = Depends(get_db)) -> dict:
    warehouses = db.scalars(select(ReturnWarehouse).order_by(ReturnWarehouse.is_default.desc(), ReturnWarehouse.id.asc())).all()
    type_configs = list_after_sale_type_configs_cached(db)
    return {
        "reason_options": DEFAULT_AFTER_SALE_REASONS,
        "warehouses": [ReturnWarehouseResponse.model_validate(item).model_dump() for item in warehouses],
        "after_sale_types": type_configs,
    }


@admin_router.get("/dashboard", response_model=AfterSaleDashboardResponse, summary="After-sale dashboard")
def get_after_sale_dashboard(
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    status: AfterSaleStatus | None = Query(default=None),
    type: AfterSaleType | None = Query(default=None),
    handler_id: int | None = Query(default=None),
    _: User = Depends(require_permission("after_sale:dashboard")),
    db: Session = Depends(get_db),
) -> AfterSaleDashboardResponse:
    return build_dashboard(
        db,
        start_time=start_time,
        end_time=end_time,
        status=status,
        after_sale_type=type,
        handler_id=handler_id,
    )


@admin_router.get("", response_model=AdminAfterSalePageResponse, summary="List after-sales for admin")
def list_admin_after_sales(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=200),
    status: AfterSaleStatus | None = None,
    type: AfterSaleType | None = Query(default=None),
    keyword: str | None = Query(default=None),
    handler_id: int | None = Query(default=None),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    export_csv: bool = Query(default=False),
    _: User = Depends(require_permission("after_sale:read")),
    db: Session = Depends(get_db),
):
    export_page_size = 5000 if export_csv else page_size
    result = list_after_sales(
        db,
        status=status,
        after_sale_type=type,
        keyword=keyword,
        handler_id=handler_id,
        start_time=start_time,
        end_time=end_time,
        page=1 if export_csv else page,
        page_size=export_page_size,
    )
    if export_csv:
        csv_text = export_after_sales_csv(result.items)
        return Response(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=after-sales.csv"},
        )
    return AdminAfterSalePageResponse(
        items=[serialize_after_sale_list_item(item, admin=True) for item in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
    )


@admin_router.get("/transaction-traces", response_model=PaginatedResponse[AfterSaleTransactionTraceResponse], summary="List transaction traces")
def list_admin_transaction_traces(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    after_sale_id: int | None = Query(default=None),
    trace_id: str | None = Query(default=None),
    branch_name: str | None = Query(default=None),
    branch_status: str | None = Query(default=None),
    _: User = Depends(require_permission("after_sale:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AfterSaleTransactionTraceResponse]:
    query = AfterSaleTransactionTraceListQuery(
        page=page,
        page_size=page_size,
        after_sale_id=after_sale_id,
        trace_id=trace_id,
        branch_name=branch_name,
        branch_status=branch_status,
    )
    stmt = select(AfterSaleTransactionTrace)
    if query.after_sale_id is not None:
        stmt = stmt.where(AfterSaleTransactionTrace.after_sale_id == query.after_sale_id)
    if query.trace_id:
        stmt = stmt.where(AfterSaleTransactionTrace.trace_id == query.trace_id)
    if query.branch_name:
        stmt = stmt.where(AfterSaleTransactionTrace.branch_name == query.branch_name)
    if query.branch_status:
        stmt = stmt.where(AfterSaleTransactionTrace.branch_status == query.branch_status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(
        stmt.order_by(AfterSaleTransactionTrace.id.desc()).offset((query.page - 1) * query.page_size).limit(query.page_size)
    ).all()
    return PaginatedResponse(
        items=[AfterSaleTransactionTraceResponse.model_validate(item) for item in items],
        total=total,
        page=query.page,
        page_size=query.page_size,
    )


@admin_router.get("/{after_sale_id:int}", response_model=AfterSaleDetailResponse, summary="Get after-sale detail for admin")
def get_admin_after_sale_detail(
    after_sale_id: int,
    _: User = Depends(require_permission("after_sale:read")),
    db: Session = Depends(get_db),
) -> AfterSaleDetailResponse:
    after_sale = get_after_sale_write_or_404(db, after_sale_id)
    if after_sale.return_tracking_no and after_sale.return_logistics_company:
        dispatch_after_sale_pipeline(after_sale.id, pipeline="return_shipping", operator="system")
    return serialize_after_sale_detail(get_after_sale_or_404(db, after_sale_id))


@admin_router.put("/{after_sale_id:int}/audit", response_model=AfterSaleDetailResponse, summary="Audit after-sale")
def audit_admin_after_sale(
    after_sale_id: int,
    payload: AdminAfterSaleAuditRequest,
    request: Request,
    current_user: User = Depends(require_permission("after_sale:update")),
    db: Session = Depends(get_db),
) -> AfterSaleDetailResponse:
    _ensure_write_idempotency(request, "admin-after-sale:audit")
    after_sale = get_after_sale_or_404(db, after_sale_id)
    updated = audit_after_sale(
        db,
        after_sale=after_sale,
        admin_user=current_user,
        approved=payload.approved,
        handler_note=payload.handler_note,
        reject_reason=payload.reject_reason,
        return_warehouse_id=payload.return_warehouse_id,
        compensation_amount=payload.compensation_amount,
        coupon_template_id=payload.coupon_template_id,
    )
    return serialize_after_sale_detail(updated)


@admin_router.put("/{after_sale_id:int}/close", response_model=AfterSaleDetailResponse, summary="Force close after-sale")
def close_admin_after_sale(
    after_sale_id: int,
    payload: AdminAfterSaleCloseRequest,
    request: Request,
    current_user: User = Depends(require_permission("after_sale:update")),
    db: Session = Depends(get_db),
) -> AfterSaleDetailResponse:
    _ensure_write_idempotency(request, "admin-after-sale:close")
    after_sale = get_after_sale_or_404(db, after_sale_id)
    return serialize_after_sale_detail(close_after_sale(db, after_sale=after_sale, operator=current_user.username, reason=payload.reason))


@admin_router.post("/batch-audit", response_model=dict, summary="Batch audit after-sales")
def batch_audit_after_sales(
    payload: AdminAfterSaleBatchAuditRequest,
    request: Request,
    current_user: User = Depends(require_permission("after_sale:update")),
    db: Session = Depends(get_db),
) -> dict:
    _ensure_write_idempotency(request, "admin-after-sale:batch-audit")
    processed_ids: list[int] = []
    for item in payload.items:
        after_sale = get_after_sale_or_404(db, item.after_sale_id)
        audit_after_sale(
            db,
            after_sale=after_sale,
            admin_user=current_user,
            approved=item.approved,
            handler_note=item.handler_note,
            return_warehouse_id=item.return_warehouse_id,
            compensation_amount=item.compensation_amount,
            coupon_template_id=item.coupon_template_id,
        )
        processed_ids.append(after_sale.id)
    db.commit()
    return {"processed_ids": processed_ids, "count": len(processed_ids)}


@admin_router.post("/{after_sale_id:int}/refund", response_model=AfterSaleDetailResponse, summary="Execute refund")
def refund_admin_after_sale(
    after_sale_id: int,
    payload: AdminRefundExecuteRequest,
    request: Request,
    current_user: User = Depends(require_permission("after_sale:refund")),
    db: Session = Depends(get_db),
) -> AfterSaleDetailResponse:
    _ensure_write_idempotency(request, "admin-after-sale:refund")
    after_sale = get_after_sale_or_404(db, after_sale_id)
    if payload.amount is not None:
        after_sale.refund_amount = payload.amount
    db.commit()
    dispatch_after_sale_pipeline(
        after_sale.id,
        pipeline="finalize",
        operator=current_user.username,
        refund_amount=str(payload.amount) if payload.amount is not None else None,
        remark=payload.remark,
    )
    db.expire_all()
    return serialize_after_sale_detail(get_after_sale_or_404(db, after_sale_id))


@admin_router.post("/{after_sale_id:int}/reship", response_model=AfterSaleDetailResponse, summary="Execute reship/exchange")
def reship_admin_after_sale(
    after_sale_id: int,
    payload: AdminReshipRequest,
    request: Request,
    current_user: User = Depends(require_permission("after_sale:reship")),
    db: Session = Depends(get_db),
) -> AfterSaleDetailResponse:
    _ensure_write_idempotency(request, "admin-after-sale:reship")
    after_sale = get_after_sale_or_404(db, after_sale_id)
    updated = reship_after_sale(
        db,
        after_sale=after_sale,
        operator=current_user.username,
        logistics_company_id=payload.logistics_company_id,
        ship_address_id=payload.ship_address_id,
        tracking_number=payload.tracking_number,
        exchange_sku_id=payload.exchange_sku_id,
    )
    return serialize_after_sale_detail(updated)


@admin_router.get("/{after_sale_id:int}/return-label", response_class=HTMLResponse, summary="Preview return shipping label")
def get_return_label_preview(
    after_sale_id: int,
    _: User = Depends(require_permission("after_sale:read")),
    db: Session = Depends(get_db),
) -> str:
    after_sale = get_after_sale_or_404(db, after_sale_id)
    if after_sale.return_warehouse is None:
        warehouse = choose_return_warehouse(db, after_sale.order)
        after_sale.return_warehouse = warehouse
        db.commit()
        db.refresh(after_sale)
    return render_return_label_html(after_sale)


@admin_router.get("/type-configs", response_model=list[AfterSaleTypeConfigResponse], summary="List after-sale type configs")
def list_after_sale_type_configs(
    _: User = Depends(require_permission("after_sale:read")),
    db: Session = Depends(get_db),
) -> list[AfterSaleTypeConfigResponse]:
    return [AfterSaleTypeConfigResponse(**item) for item in list_after_sale_type_configs_cached(db, force_refresh=True)]


@admin_router.post("/type-configs", response_model=AfterSaleTypeConfigResponse, summary="Create after-sale type config")
def create_after_sale_type_config(
    payload: AfterSaleTypeConfigCreateRequest,
    request: Request,
    _: User = Depends(require_permission("after_sale:update")),
    db: Session = Depends(get_db),
) -> AfterSaleTypeConfigResponse:
    _ensure_write_idempotency(request, "admin-after-sale:type-config-create")
    item = AfterSaleTypeConfig(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    invalidate_after_sale_type_cache()
    refresh_after_sale_type_cache(db)
    return AfterSaleTypeConfigResponse.model_validate(item)


@admin_router.put("/type-configs/{config_id}", response_model=AfterSaleTypeConfigResponse, summary="Update after-sale type config")
def update_after_sale_type_config(
    config_id: int,
    payload: AfterSaleTypeConfigUpdateRequest,
    request: Request,
    _: User = Depends(require_permission("after_sale:update")),
    db: Session = Depends(get_db),
) -> AfterSaleTypeConfigResponse:
    _ensure_write_idempotency(request, "admin-after-sale:type-config-update")
    item = db.get(AfterSaleTypeConfig, config_id)
    if item is None:
        raise HTTPException(status_code=404, detail="After-sale type config not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    invalidate_after_sale_type_cache()
    refresh_after_sale_type_cache(db)
    return AfterSaleTypeConfigResponse.model_validate(item)


@admin_router.post("/{after_sale_id:int}/quality-inspection", response_model=AfterSaleDetailResponse, summary="Submit quality inspection")
def submit_quality_inspection(
    after_sale_id: int,
    payload: AdminAfterSaleQualityInspectRequest,
    request: Request,
    current_user: User = Depends(require_permission("after_sale:update")),
    db: Session = Depends(get_db),
) -> AfterSaleDetailResponse:
    _ensure_write_idempotency(request, "admin-after-sale:quality-inspection")
    after_sale = get_after_sale_or_404(db, after_sale_id)
    return serialize_after_sale_detail(inspect_after_sale(db, after_sale=after_sale, payload=payload, operator=current_user.username))


@admin_router.get("/{after_sale_id:int}/transaction-traces", response_model=list[AfterSaleTransactionTraceResponse], summary="List transaction traces")
def list_after_sale_transaction_traces(
    after_sale_id: int,
    _: User = Depends(require_permission("after_sale:read")),
    db: Session = Depends(get_db),
) -> list[AfterSaleTransactionTraceResponse]:
    items = db.scalars(
        select(AfterSaleTransactionTrace)
        .where(AfterSaleTransactionTrace.after_sale_id == after_sale_id)
        .order_by(AfterSaleTransactionTrace.id.asc())
    ).all()
    return [AfterSaleTransactionTraceResponse.model_validate(item) for item in items]
