from celery import Celery
from celery.schedules import crontab
from kombu import Queue
import os

from app.core.config import settings

celery_app = Celery("youzan_lite", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_track_started=True,
    timezone=settings.celery_timezone,
    beat_schedule_filename=os.path.join(settings.app_storage_dir, "celerybeat-schedule"),
    worker_prefetch_multiplier=settings.celery_worker_prefetch_multiplier,
    worker_concurrency=settings.celery_worker_concurrency,
    worker_max_tasks_per_child=settings.celery_worker_max_tasks_per_child,
    task_acks_late=settings.celery_task_acks_late,
    task_default_queue=settings.celery_default_queue,
    task_queues=(
        Queue(settings.celery_default_queue),
        Queue(settings.celery_refund_queue),
        Queue(settings.celery_finalize_queue),
        Queue(settings.celery_finalize_side_effects_queue),
    ),
    task_routes={
        "after_sales.process_refund": {"queue": settings.celery_refund_queue},
        "after_sales.process_finalize": {"queue": settings.celery_finalize_queue},
        "after_sales.process_finalize_side_effects": {"queue": settings.celery_finalize_side_effects_queue},
        "payments.retry_failed_refunds": {"queue": settings.celery_refund_queue},
    },
    imports=("app.tasks.asset_tasks", "app.tasks.payment_tasks", "app.tasks.after_sale_tasks"),
    beat_schedule={
        "assets-daily-digest-webhook": {
            "task": "assets.send_audit_digest_notification",
            "schedule": crontab(
                hour=settings.asset_audit_daily_report_hour,
                minute=settings.asset_audit_daily_report_minute,
            ),
        },
        "payments-retry-failed-refunds": {
            "task": "payments.retry_failed_refunds",
            "schedule": 300.0,
        },
        "logistics-sync-after-sale-tracking": {
            "task": "logistics.sync_after_sale_tracking",
            "schedule": 180.0,
        },
        "orders-auto-confirm-receipt": {
            "task": "orders.auto_confirm_shipped_orders",
            "schedule": 300.0,
        },
        "audit-cleanup-expired-logs": {
            "task": "audit.cleanup_expired_logs",
            "schedule": crontab(hour=3, minute=0),
        },
    },
)

import app.tasks.asset_tasks  # noqa: F401,E402
import app.tasks.after_sale_tasks  # noqa: F401,E402
import app.tasks.payment_tasks  # noqa: F401,E402
