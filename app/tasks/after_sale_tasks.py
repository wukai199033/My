from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.core.cache import publish
from app.db.session import SessionLocal
from app.main import app
from app.models.entities import AfterSale, AfterSaleLog, AfterSaleStatus, AfterSaleTransactionTrace, AfterSaleType, RefundRecordStatus
from app.services.after_sale_enterprise import AFTER_SALE_EVENT_CHANNEL, record_transaction_trace
from app.services.after_sales import (
    execute_refund,
    finalize_after_sale,
    get_after_sale_or_404,
    needs_post_finish_side_effects,
    run_post_finish_side_effects,
    sync_return_logistics,
)
from app.services.after_sale_async import should_run_async_eagerly
from app.tasks.celery_app import celery_app


def _session_factory():
    return getattr(app.state, "testing_session_factory", SessionLocal)


def _now_epoch_ms() -> int:
    return int(time.time() * 1000)


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_after_sale(db, after_sale_id: int) -> AfterSale | None:
    return db.scalar(
        select(AfterSale)
        .where(AfterSale.id == after_sale_id)
        .options(
            joinedload(AfterSale.order),
            joinedload(AfterSale.order_item),
            joinedload(AfterSale.refund_records),
        )
    )


def _load_after_sale_for_refund(db, after_sale_id: int) -> AfterSale | None:
    return db.scalar(
        select(AfterSale)
        .where(AfterSale.id == after_sale_id)
        .options(
            joinedload(AfterSale.order),
            joinedload(AfterSale.refund_records),
        )
    )


def _load_after_sale_for_finalize(db, after_sale_id: int) -> AfterSale | None:
    return db.scalar(select(AfterSale).where(AfterSale.id == after_sale_id))


def _requires_refund(after_sale: AfterSale) -> bool:
    return after_sale.type in {AfterSaleType.return_refund, AfterSaleType.refund_only, AfterSaleType.price_guarantee}


def _has_successful_refund(after_sale: AfterSale) -> bool:
    return any(record.status == RefundRecordStatus.success for record in after_sale.refund_records)


def _dispatch_stage(
    stage: str,
    *,
    after_sale_id: int,
    operator: str = "system",
    refund_amount: str | None = None,
    remark: str | None = None,
    enqueued_at_ms: int | None = None,
) -> int:
    task_map = {
        "pipeline": process_after_sale_pipeline,
        "logistics_sync": process_after_sale_logistics_sync,
        "refund": process_after_sale_refund,
        "finalize": process_after_sale_finalize,
        "finalize_side_effects": process_after_sale_finalize_side_effects,
    }
    task = task_map[stage]
    kwargs = {
        "after_sale_id": after_sale_id,
        "operator": operator,
        "refund_amount": refund_amount,
        "remark": remark,
        "enqueued_at_ms": enqueued_at_ms or _now_epoch_ms(),
    }
    if should_run_async_eagerly():
        return task(**kwargs)
    task.delay(**kwargs)
    return after_sale_id


def _record_pipeline_stage_trace(
    db,
    *,
    after_sale: AfterSale,
    stage: str,
    started_at_iso: str,
    finished_at_iso: str,
    duration_ms: float,
    enqueued_at_ms: int | None,
    branch_status: str = "success",
    rollback_log: str | None = None,
    extra_payload: dict[str, Any] | None = None,
) -> None:
    started_at_epoch_ms = int(datetime.fromisoformat(started_at_iso).timestamp() * 1000)
    payload: dict[str, Any] = {
        "stage": stage,
        "started_at": started_at_iso,
        "finished_at": finished_at_iso,
        "duration_ms": round(duration_ms, 2),
    }
    if enqueued_at_ms is not None:
        payload["enqueued_at_ms"] = enqueued_at_ms
        payload["queue_wait_ms"] = max(0, started_at_epoch_ms - enqueued_at_ms)
    if extra_payload:
        payload.update(extra_payload)
    record_transaction_trace(
        db,
        after_sale=after_sale,
        branch_name=f"pipeline_{stage}",
        branch_status=branch_status,
        payload=payload,
        rollback_log=rollback_log,
    )


@celery_app.task(name="after_sales.process_pipeline")
def process_after_sale_pipeline(
    after_sale_id: int,
    *,
    pipeline: str,
    operator: str = "system",
    refund_amount: str | None = None,
    remark: str | None = None,
    enqueued_at_ms: int | None = None,
) -> int:
    db = _session_factory()()
    try:
        after_sale = _load_after_sale(db, after_sale_id)
        if after_sale is None:
            return 0
        if refund_amount is not None:
            after_sale.refund_amount = Decimal(refund_amount)
            db.commit()
        if pipeline == "return_shipping":
            return _dispatch_stage(
                "logistics_sync",
                after_sale_id=after_sale_id,
                operator=operator,
                refund_amount=refund_amount,
                remark=remark,
            )
        if pipeline == "finalize":
            next_stage = "refund" if _requires_refund(after_sale) and not _has_successful_refund(after_sale) else "finalize"
            return _dispatch_stage(
                next_stage,
                after_sale_id=after_sale_id,
                operator=operator,
                refund_amount=refund_amount,
                remark=remark,
            )
        raise ValueError(f"Unsupported after-sale pipeline: {pipeline}")
    finally:
        db.close()


@celery_app.task(name="after_sales.process_logistics_sync")
def process_after_sale_logistics_sync(
    after_sale_id: int,
    *,
    operator: str = "system",
    refund_amount: str | None = None,
    remark: str | None = None,
    enqueued_at_ms: int | None = None,
) -> int:
    db = _session_factory()()
    started_perf = time.perf_counter()
    started_at_iso = _utcnow_iso()
    try:
        after_sale = _load_after_sale(db, after_sale_id)
        if after_sale is None:
            return 0

        sync_return_logistics(db, after_sale)
        finished_at_iso = _utcnow_iso()
        _record_pipeline_stage_trace(
            db,
            after_sale=after_sale,
            stage="logistics_sync",
            started_at_iso=started_at_iso,
            finished_at_iso=finished_at_iso,
            duration_ms=(time.perf_counter() - started_perf) * 1000,
            enqueued_at_ms=enqueued_at_ms,
            extra_payload={"status": after_sale.status.value},
        )
        db.commit()
        if after_sale.status == AfterSaleStatus.checking:
            next_stage = "refund" if _requires_refund(after_sale) and not _has_successful_refund(after_sale) else "finalize"
            _dispatch_stage(
                next_stage,
                after_sale_id=after_sale_id,
                operator=operator,
                refund_amount=refund_amount,
                remark=remark,
            )
        return after_sale.id
    finally:
        db.close()


@celery_app.task(name="after_sales.process_refund")
def process_after_sale_refund(
    after_sale_id: int,
    *,
    operator: str = "system",
    refund_amount: str | None = None,
    remark: str | None = None,
    enqueued_at_ms: int | None = None,
) -> int:
    db = _session_factory()()
    started_perf = time.perf_counter()
    started_at_iso = _utcnow_iso()
    try:
        after_sale = _load_after_sale_for_refund(db, after_sale_id)
        if after_sale is None:
            return 0
        if refund_amount is not None:
            after_sale.refund_amount = Decimal(refund_amount)
        if _requires_refund(after_sale) and not _has_successful_refund(after_sale):
            execute_refund(
                db,
                after_sale,
                operator=operator,
                remark=remark,
                amount=Decimal(refund_amount) if refund_amount is not None else None,
            )
        finished_at_iso = _utcnow_iso()
        _record_pipeline_stage_trace(
            db,
            after_sale=after_sale,
            stage="refund",
            started_at_iso=started_at_iso,
            finished_at_iso=finished_at_iso,
            duration_ms=(time.perf_counter() - started_perf) * 1000,
            enqueued_at_ms=enqueued_at_ms,
            extra_payload={
                "status": after_sale.status.value,
                "refund_required": _requires_refund(after_sale),
                "refund_success": _has_successful_refund(after_sale),
            },
        )
        db.commit()
        _dispatch_stage(
            "finalize",
            after_sale_id=after_sale_id,
            operator=operator,
            refund_amount=refund_amount,
            remark=remark,
        )
        return after_sale.id
    finally:
        db.close()


@celery_app.task(name="after_sales.process_finalize")
def process_after_sale_finalize(
    after_sale_id: int,
    *,
    operator: str = "system",
    refund_amount: str | None = None,
    remark: str | None = None,
    enqueued_at_ms: int | None = None,
) -> int:
    del remark
    db = _session_factory()()
    started_perf = time.perf_counter()
    started_at_iso = _utcnow_iso()
    try:
        after_sale = _load_after_sale_for_finalize(db, after_sale_id)
        if after_sale is None:
            return 0
        if refund_amount is not None:
            after_sale.refund_amount = Decimal(refund_amount)
        if after_sale.status != AfterSaleStatus.finished:
            finalize_after_sale(db, after_sale, operator=operator, defer_post_finish_side_effects=True)
        finished_at_iso = _utcnow_iso()
        _record_pipeline_stage_trace(
            db,
            after_sale=after_sale,
            stage="finalize",
            started_at_iso=started_at_iso,
            finished_at_iso=finished_at_iso,
            duration_ms=(time.perf_counter() - started_perf) * 1000,
            enqueued_at_ms=enqueued_at_ms,
            extra_payload={"status": after_sale.status.value},
        )
        db.commit()
        if needs_post_finish_side_effects(after_sale):
            _dispatch_stage(
                "finalize_side_effects",
                after_sale_id=after_sale_id,
                operator=operator,
            )
        return after_sale.id
    finally:
        db.close()


@celery_app.task(name="after_sales.process_finalize_side_effects")
def process_after_sale_finalize_side_effects(
    after_sale_id: int,
    *,
    operator: str = "system",
    refund_amount: str | None = None,
    remark: str | None = None,
    enqueued_at_ms: int | None = None,
) -> int:
    del refund_amount, remark
    db = _session_factory()()
    started_perf = time.perf_counter()
    started_at_iso = _utcnow_iso()
    try:
        after_sale = _load_after_sale(db, after_sale_id)
        if after_sale is None:
            return 0
        if after_sale.status != AfterSaleStatus.finished:
            return after_sale.id
        if needs_post_finish_side_effects(after_sale):
            run_post_finish_side_effects(db, after_sale, operator=operator)
        finished_at_iso = _utcnow_iso()
        _record_pipeline_stage_trace(
            db,
            after_sale=after_sale,
            stage="finalize_side_effects",
            started_at_iso=started_at_iso,
            finished_at_iso=finished_at_iso,
            duration_ms=(time.perf_counter() - started_perf) * 1000,
            enqueued_at_ms=enqueued_at_ms,
            extra_payload={"status": after_sale.status.value},
        )
        db.commit()
        return after_sale.id
    finally:
        db.close()


@celery_app.task(name="after_sales.flush_side_effects")
def flush_after_sale_side_effects(payloads: list[dict[str, Any]]) -> int:
    processed = 0
    db = _session_factory()()
    try:
        for payload in payloads:
            side_effect_type = payload.get("type")
            if side_effect_type == "log":
                db.add(
                    AfterSaleLog(
                        after_sale_id=payload["after_sale_id"],
                        action=payload["action"],
                        operator=payload["operator"],
                        content=payload["content"],
                        from_flow_status=payload.get("from_flow_status"),
                        to_flow_status=payload.get("to_flow_status"),
                        duration_ms=payload.get("duration_ms"),
                        trace_id=payload.get("trace_id"),
                        detail=payload.get("detail"),
                    )
                )
            elif side_effect_type == "trace":
                db.add(
                    AfterSaleTransactionTrace(
                        trace_id=payload["trace_id"],
                        after_sale_id=payload["after_sale_id"],
                        branch_name=payload["branch_name"],
                        branch_status=payload["branch_status"],
                        payload=payload.get("payload"),
                        rollback_log=payload.get("rollback_log"),
                    )
                )
            elif side_effect_type == "event":
                event_payload = {
                    "type": payload["event"],
                    "customer_id": payload["customer_id"],
                    "after_sale_id": payload["after_sale_id"],
                    "after_sale_no": payload["after_sale_no"],
                    "detail": payload["detail"],
                }
                publish(payload["channel"], event_payload)
            elif side_effect_type == "notification":
                # Notification is currently modeled as a lightweight realtime event mirror.
                event_payload = {
                    "type": "after_sale.notification",
                    "customer_id": payload["customer_id"],
                    "after_sale_id": payload["after_sale_id"],
                    "after_sale_no": payload["after_sale_no"],
                    "detail": {"title": payload["title"], "content": payload["content"]},
                }
                publish(AFTER_SALE_EVENT_CHANNEL, event_payload)
            processed += 1
        db.commit()
        return processed
    finally:
        db.close()
