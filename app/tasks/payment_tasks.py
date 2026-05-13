from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.entities import AfterSale, AfterSaleStatus, AuditLog, Order, OrderStatus, Payment, PaymentStatus, Product, ProductSku, RefundRecord, RefundRecordStatus
from app.services.order_fulfillment import auto_confirm_shipped_orders
from app.services.after_sales import retry_failed_refund, sync_return_logistics
from app.services.payment_gateways import get_payment_gateway
from app.tasks.celery_app import celery_app


def _restore_order_stock(order: Order, db) -> None:
    for item in order.items:
        product = db.get(Product, item.product_id)
        if product is not None:
            product.stock += item.quantity
        if item.sku_id is not None:
            sku = db.get(ProductSku, item.sku_id)
            if sku is not None:
                sku.stock += item.quantity


@celery_app.task(name="payments.query_pending_payments")
def query_pending_payments() -> int:
    checked = 0
    db = SessionLocal()
    try:
        stmt = select(Payment).where(Payment.status == PaymentStatus.pending).order_by(Payment.id.desc())
        for payment in db.scalars(stmt).all():
            if payment.transaction_id is None:
                continue
            gateway = get_payment_gateway(payment.channel, db)
            remote = gateway.query_order(payment)
            remote_status = str(remote.get("status", "")).lower()
            if remote_status in {"success", "trade_success", "successfully_paid"}:
                payment.status = PaymentStatus.success
                payment.paid_at = datetime.now(timezone.utc)
                payment.callback_payload = remote
                payment.order.status = OrderStatus.paid
                payment.order.payment_status = PaymentStatus.success
                payment.order.paid_at = payment.paid_at
            checked += 1
        db.commit()
        return checked
    finally:
        db.close()


@celery_app.task(name="payments.close_expired_orders")
def close_expired_orders() -> int:
    threshold = datetime.now(timezone.utc) - timedelta(minutes=30)
    closed = 0
    db = SessionLocal()
    try:
        stmt = select(Order).where(Order.status == OrderStatus.pending, Order.payment_status == PaymentStatus.pending, Order.created_at <= threshold)
        for order in db.scalars(stmt).all():
            payment = db.scalar(select(Payment).where(Payment.order_id == order.id, Payment.status == PaymentStatus.pending).order_by(Payment.id.desc()))
            if payment is not None:
                gateway = get_payment_gateway(payment.channel, db)
                try:
                    payment.callback_payload = gateway.close_order(payment)
                except Exception as exc:
                    payment.callback_payload = {"status": "close_failed", "detail": str(exc)}
            _restore_order_stock(order, db)
            order.status = OrderStatus.closed
            order.payment_status = PaymentStatus.failed
            if payment is not None:
                payment.status = PaymentStatus.failed
            closed += 1
        db.commit()
        return closed
    finally:
        db.close()


@celery_app.task(name="payments.retry_failed_refunds")
def retry_failed_refunds() -> int:
    retried = 0
    db = SessionLocal()
    try:
        stmt = select(RefundRecord).where(
            RefundRecord.status == RefundRecordStatus.failed,
            RefundRecord.next_retry_at.is_not(None),
            RefundRecord.next_retry_at <= datetime.now(timezone.utc),
        )
        for refund_record in db.scalars(stmt).all():
            retry_failed_refund(db, refund_record)
            retried += 1
        db.commit()
        return retried
    finally:
        db.close()


@celery_app.task(name="logistics.sync_after_sale_tracking")
def sync_after_sale_tracking() -> int:
    synced = 0
    db = SessionLocal()
    try:
        after_sales = db.scalars(
            select(AfterSale).where(
                AfterSale.return_tracking_no.is_not(None),
                AfterSale.return_logistics_company.is_not(None),
                AfterSale.status.in_(
                    [
                        AfterSaleStatus.approved,
                        AfterSaleStatus.wait_return,
                        AfterSaleStatus.returned,
                        AfterSaleStatus.checking,
                    ]
                ),
            )
        ).all()
        for item in after_sales:
            sync_return_logistics(db, item)
            synced += 1
        db.commit()
        return synced
    finally:
        db.close()


@celery_app.task(name="orders.auto_confirm_shipped_orders")
def auto_confirm_shipped_orders_task() -> int:
    db = SessionLocal()
    try:
        return auto_confirm_shipped_orders(db)
    finally:
        db.close()


@celery_app.task(name="audit.cleanup_expired_logs")
def cleanup_expired_audit_logs() -> int:
    db = SessionLocal()
    try:
        threshold = datetime.now(timezone.utc) - timedelta(days=180)
        expired_logs = db.scalars(select(AuditLog).where(AuditLog.created_at < threshold)).all()
        deleted = len(expired_logs)
        for item in expired_logs:
            db.delete(item)
        db.commit()
        return deleted
    finally:
        db.close()
