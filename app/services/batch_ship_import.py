from __future__ import annotations

import csv
import io
from collections.abc import Iterable

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.entities import Order, OrderStatus, ShippingStatus
from app.schemas.logistics import BatchShipImportPreviewItem, BatchShipImportPreviewResponse


def _normalize_row(row: dict[str, object]) -> tuple[int | None, str]:
    raw_order_id = row.get("order_id") or row.get("orderId") or row.get("订单ID") or row.get("订单id")
    raw_tracking_number = (
        row.get("tracking_number")
        or row.get("trackingNumber")
        or row.get("运单号")
        or row.get("快递单号")
        or row.get("物流单号")
        or ""
    )
    try:
        order_id = int(raw_order_id) if raw_order_id not in (None, "") else None
    except (TypeError, ValueError):
        order_id = None
    tracking_number = str(raw_tracking_number or "").strip()
    return order_id, tracking_number


def _read_csv_rows(content: bytes) -> list[dict[str, object]]:
    decoded = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(decoded))
    return [dict(row) for row in reader]


def _read_excel_rows(content: bytes) -> list[dict[str, object]]:
    try:
        from openpyxl import load_workbook
    except ModuleNotFoundError as exc:
        raise HTTPException(status_code=500, detail="服务端缺少 openpyxl 依赖，暂无法解析 Excel 文件") from exc

    workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    sheet = workbook[workbook.sheetnames[0]]
    rows_iter = sheet.iter_rows(values_only=True)
    headers = [str(cell or "").strip() for cell in next(rows_iter, ())]
    if not any(headers):
        return []
    rows: list[dict[str, object]] = []
    for values in rows_iter:
        row = {headers[index]: values[index] for index in range(min(len(headers), len(values)))}
        rows.append(row)
    return rows


def parse_batch_ship_import_file(upload: UploadFile, content: bytes) -> list[dict[str, object]]:
    filename = (upload.filename or "").lower()
    if filename.endswith(".csv"):
        return _read_csv_rows(content)
    if filename.endswith(".xlsx") or filename.endswith(".xlsm") or filename.endswith(".xltx") or filename.endswith(".xltm"):
        return _read_excel_rows(content)
    if filename.endswith(".xls"):
        raise HTTPException(status_code=400, detail="暂不支持 .xls，请转换为 .xlsx 后再上传")
    raise HTTPException(status_code=400, detail="仅支持 .xlsx / .csv 文件")


def build_batch_ship_import_preview(db: Session, rows: Iterable[dict[str, object]]) -> BatchShipImportPreviewResponse:
    normalized: list[tuple[int, int | None, str]] = []
    for index, row in enumerate(rows, start=2):
        normalized.append((index, *_normalize_row(row)))

    order_ids = [order_id for _, order_id, _ in normalized if order_id is not None]
    orders = db.scalars(
        select(Order)
        .options(joinedload(Order.customer), joinedload(Order.logistics_company))
        .where(Order.id.in_(order_ids))
    ).all()
    orders_map = {order.id: order for order in orders}

    seen_order_ids: set[int] = set()
    items: list[BatchShipImportPreviewItem] = []
    for row_no, order_id, tracking_number in normalized:
        if order_id is None:
            items.append(BatchShipImportPreviewItem(row_no=row_no, detail="订单 ID 无效"))
            continue
        if not tracking_number:
            items.append(BatchShipImportPreviewItem(row_no=row_no, order_id=order_id, detail="运单号为空"))
            continue
        if order_id in seen_order_ids:
            order = orders_map.get(order_id)
            items.append(
                BatchShipImportPreviewItem(
                    row_no=row_no,
                    order_id=order_id,
                    order_no=order.order_no if order else None,
                    customer_name=order.customer_name if order else None,
                    order_status=order.status.value if order else None,
                    payment_status=order.payment_status.value if order else None,
                    shipping_status=order.shipping_status.value if order else None,
                    tracking_number=tracking_number,
                    matched=order is not None,
                    shippable=False,
                    detail="文件中存在重复订单 ID，请仅保留一行",
                )
            )
            continue

        seen_order_ids.add(order_id)
        order = orders_map.get(order_id)
        if order is None:
            items.append(
                BatchShipImportPreviewItem(
                    row_no=row_no,
                    order_id=order_id,
                    tracking_number=tracking_number,
                    detail="订单不存在",
                )
            )
            continue

        detail = "可导入"
        shippable = True
        if order.status != OrderStatus.paid:
            detail = "订单不是已支付状态"
            shippable = False
        elif order.shipping_status == ShippingStatus.shipped:
            detail = "订单已发货"
            shippable = False

        items.append(
            BatchShipImportPreviewItem(
                row_no=row_no,
                order_id=order.id,
                order_no=order.order_no,
                customer_name=order.customer_name,
                order_status=order.status.value,
                payment_status=order.payment_status.value,
                shipping_status=order.shipping_status.value,
                tracking_number=tracking_number,
                matched=True,
                shippable=shippable,
                detail=detail,
            )
        )

    matched_count = sum(1 for item in items if item.matched)
    shippable_count = sum(1 for item in items if item.shippable)
    return BatchShipImportPreviewResponse(
        total_rows=len(normalized),
        matched_count=matched_count,
        shippable_count=shippable_count,
        failed_count=len(items) - shippable_count,
        items=items,
    )
