from __future__ import annotations

import os
from typing import Any

from sqlalchemy import event
from sqlalchemy.orm import Session

PENDING_AFTER_SALE_SIDE_EFFECTS_KEY = "pending_after_sale_side_effects"


def should_run_async_eagerly() -> bool:
    return os.getenv("PYTEST_CURRENT_TEST") is not None or os.getenv("AFTER_SALE_ASYNC_EAGER") == "1"


def dispatch_after_sale_pipeline(
    after_sale_id: int,
    *,
    pipeline: str,
    operator: str = "system",
    refund_amount: str | None = None,
    remark: str | None = None,
) -> None:
    if pipeline == "return_shipping":
        if should_run_async_eagerly():
            from app.tasks.after_sale_tasks import process_after_sale_logistics_sync

            process_after_sale_logistics_sync(
                after_sale_id=after_sale_id,
                operator=operator,
                refund_amount=refund_amount,
                remark=remark,
            )
            return

        from app.tasks.after_sale_tasks import process_after_sale_logistics_sync

        process_after_sale_logistics_sync.delay(
            after_sale_id=after_sale_id,
            operator=operator,
            refund_amount=refund_amount,
            remark=remark,
        )
        return

    if should_run_async_eagerly():
        from app.tasks.after_sale_tasks import process_after_sale_pipeline

        process_after_sale_pipeline(
            after_sale_id=after_sale_id,
            pipeline=pipeline,
            operator=operator,
            refund_amount=refund_amount,
            remark=remark,
        )
        return

    from app.tasks.after_sale_tasks import process_after_sale_pipeline

    process_after_sale_pipeline.delay(
        after_sale_id=after_sale_id,
        pipeline=pipeline,
        operator=operator,
        refund_amount=refund_amount,
        remark=remark,
    )


def enqueue_after_sale_side_effect(db: Session, payload: dict[str, Any]) -> None:
    db.info.setdefault(PENDING_AFTER_SALE_SIDE_EFFECTS_KEY, []).append(payload)


def dispatch_after_sale_side_effects(payloads: list[dict[str, Any]]) -> None:
    if not payloads:
        return
    if should_run_async_eagerly():
        from app.tasks.after_sale_tasks import flush_after_sale_side_effects

        flush_after_sale_side_effects(payloads)
        return

    from app.tasks.after_sale_tasks import flush_after_sale_side_effects

    flush_after_sale_side_effects.delay(payloads)


@event.listens_for(Session, "after_commit")
def _dispatch_pending_after_sale_side_effects(session: Session) -> None:
    payloads = list(session.info.pop(PENDING_AFTER_SALE_SIDE_EFFECTS_KEY, []))
    if payloads:
        dispatch_after_sale_side_effects(payloads)


@event.listens_for(Session, "after_rollback")
def _clear_pending_after_sale_side_effects(session: Session) -> None:
    session.info.pop(PENDING_AFTER_SALE_SIDE_EFFECTS_KEY, None)
