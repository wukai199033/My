from __future__ import annotations

import argparse
import json
import math
import statistics
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib import request

from sqlalchemy import delete, insert, select, update

from app.db.session import SessionLocal
from app.models.entities import (
    Customer,
    FeedbackEntry,
    FeedbackStatus,
    FeedbackType,
    Order,
    OrderItem,
    OrderStatus,
    PaymentStatus,
    Product,
    ProductCategory,
    ProductReview,
    ProductReviewLike,
    ProductSku,
    ProductStatus,
    ReviewStatus,
    ShippingStatus,
)


BENCH_PREFIX = "bench_sort_"


@dataclass
class BenchmarkCase:
    name: str
    url: str


def _json_request(url: str, *, method: str = "GET", payload: dict | None = None, headers: dict[str, str] | None = None) -> dict:
    body = None
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
    req = request.Request(url, data=body, headers=req_headers, method=method)
    with request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def benchmark_case(case: BenchmarkCase, headers: dict[str, str], *, warmup_runs: int, runs: int) -> dict[str, float | str]:
    for _ in range(warmup_runs):
        _json_request(case.url, headers=headers)

    durations: list[float] = []
    for _ in range(runs):
        started = time.perf_counter()
        _json_request(case.url, headers=headers)
        durations.append(round((time.perf_counter() - started) * 1000, 2))

    ordered = sorted(durations)
    p95_index = max(0, math.ceil(len(ordered) * 0.95) - 1)
    return {
        "name": case.name,
        "runs": runs,
        "avg_ms": round(statistics.mean(durations), 2),
        "p95_ms": ordered[p95_index],
        "max_ms": max(durations),
        "min_ms": min(durations),
    }


def login(base_url: str, username: str, password: str) -> dict[str, str]:
    token = _json_request(
        f"{base_url}/auth/login",
        method="POST",
        payload={"username": username, "password": password},
    )
    return {"Authorization": f"Bearer {token['access_token']}"}


def cleanup_benchmark_data(prefix: str) -> None:
    db = SessionLocal()
    try:
        synthetic_review_ids = db.scalars(
            select(ProductReview.id).where(ProductReview.content.like(f"{prefix}%"))
        ).all()
        synthetic_order_item_ids = db.scalars(
            select(OrderItem.id).where(OrderItem.product_name.like(f"{prefix}%"))
        ).all()
        synthetic_order_ids = db.scalars(
            select(Order.id).where(Order.order_no.like(f"{prefix}%"))
        ).all()
        synthetic_product_ids = db.scalars(
            select(Product.id).where(Product.slug.like(f"{prefix}%"))
        ).all()
        synthetic_customer_ids = db.scalars(
            select(Customer.id).where(Customer.name.like(f"{prefix}%"))
        ).all()

        if synthetic_review_ids:
            db.execute(delete(ProductReviewLike).where(ProductReviewLike.review_id.in_(synthetic_review_ids)))
            db.execute(delete(ProductReview).where(ProductReview.id.in_(synthetic_review_ids)))
        if synthetic_order_item_ids:
            db.execute(delete(OrderItem).where(OrderItem.id.in_(synthetic_order_item_ids)))
        if synthetic_order_ids:
            db.execute(delete(Order).where(Order.id.in_(synthetic_order_ids)))
        if synthetic_product_ids:
            db.execute(delete(ProductSku).where(ProductSku.product_id.in_(synthetic_product_ids)))
            db.execute(delete(Product).where(Product.id.in_(synthetic_product_ids)))
        db.execute(delete(ProductCategory).where(ProductCategory.code.like(f"{prefix}%")))
        if synthetic_customer_ids:
            db.execute(delete(FeedbackEntry).where(FeedbackEntry.customer_id.in_(synthetic_customer_ids)))
            db.execute(delete(ProductReviewLike).where(ProductReviewLike.customer_id.in_(synthetic_customer_ids)))
            db.execute(delete(Customer).where(Customer.id.in_(synthetic_customer_ids)))
        db.commit()
    finally:
        db.close()


def cleanup_all_benchmark_data() -> None:
    cleanup_benchmark_data(BENCH_PREFIX)


def seed_benchmark_data(prefix: str, *, feedback_count: int, review_count: int, likes_per_review: int) -> dict[str, int]:
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        category_id = db.execute(
            insert(ProductCategory).returning(ProductCategory.id),
            [
                {
                    "name": f"{prefix}分类",
                    "code": f"{prefix}category",
                    "description": "sorting benchmark category",
                    "sort_order": 0,
                    "created_at": now,
                    "updated_at": now,
                }
            ],
        ).scalar_one()

        product_rows = []
        for idx in range(review_count):
            product_rows.append(
                {
                    "category_id": category_id,
                    "name": f"{prefix}商品{idx:04d}",
                    "slug": f"{prefix}product-{idx:04d}",
                    "subtitle": "sorting benchmark",
                    "description": "synthetic product for sorting benchmark",
                    "price": 99.0 + (idx % 7),
                    "market_price": 199.0 + (idx % 9),
                    "stock": 9999,
                    "sales_count": idx * likes_per_review,
                    "cover_image": None,
                    "images": [],
                    "status": ProductStatus.active,
                    "created_at": now - timedelta(minutes=idx),
                    "updated_at": now - timedelta(minutes=idx),
                }
            )
        product_ids = list(db.execute(insert(Product).returning(Product.id), product_rows).scalars().all())

        sku_rows = []
        for idx, product_id in enumerate(product_ids):
            sku_rows.append(
                {
                    "product_id": product_id,
                    "sku_code": f"{prefix}SKU{idx:04d}",
                    "title": f"{prefix}规格{idx:04d}",
                    "price": 99.0 + (idx % 7),
                    "market_price": 129.0 + (idx % 5),
                    "stock": 9999,
                    "image": None,
                    "is_default": True,
                    "created_at": now - timedelta(minutes=idx),
                    "updated_at": now - timedelta(minutes=idx),
                }
            )
        sku_ids = list(db.execute(insert(ProductSku).returning(ProductSku.id), sku_rows).scalars().all())

        review_customer_rows = []
        for idx in range(review_count):
            review_customer_rows.append(
                {
                    "name": f"{prefix}评测用户{idx:04d}",
                    "email": f"{prefix}reviewer{idx:04d}@example.com",
                    "phone": None,
                    "tags": [],
                    "points": 0,
                    "avatar_url": None,
                    "member_level_id": None,
                    "created_at": now - timedelta(days=1, minutes=idx),
                    "updated_at": now - timedelta(days=1, minutes=idx),
                }
            )
        review_customer_ids = list(db.execute(insert(Customer).returning(Customer.id), review_customer_rows).scalars().all())

        like_customer_rows = []
        for idx in range(feedback_count):
            like_customer_rows.append(
                {
                    "name": f"{prefix}压测用户{idx:05d}",
                    "email": f"{prefix}bench{idx:05d}@example.com",
                    "phone": None,
                    "tags": [],
                    "points": 0,
                    "avatar_url": None,
                    "member_level_id": None,
                    "created_at": now - timedelta(hours=12, minutes=idx % 300),
                    "updated_at": now - timedelta(hours=12, minutes=idx % 300),
                }
            )
        like_customer_ids = list(db.execute(insert(Customer).returning(Customer.id), like_customer_rows).scalars().all())

        order_rows = []
        for idx, customer_id in enumerate(review_customer_ids):
            order_rows.append(
                {
                    "order_no": f"{prefix}ORDER{idx:05d}",
                    "customer_id": customer_id,
                    "user_id": None,
                    "promotion_id": None,
                    "user_coupon_id": None,
                    "seckill_id": None,
                    "logistics_company_id": None,
                    "ship_address_id": None,
                    "user_address_id": None,
                    "status": OrderStatus.paid,
                    "payment_status": PaymentStatus.success,
                    "shipping_status": ShippingStatus.unshipped,
                    "total_amount": 99.0 + (idx % 7),
                    "discount_amount": 0,
                    "payable_amount": 99.0 + (idx % 7),
                    "remark": "sorting benchmark",
                    "tracking_number": None,
                    "delivery_contact": f"{prefix}收件人{idx:04d}",
                    "delivery_phone": "13800000000",
                    "delivery_province": "浙江省",
                    "delivery_city": "杭州市",
                    "delivery_district": "西湖区",
                    "delivery_detail": "压测路 1 号",
                    "paid_at": now - timedelta(hours=6, minutes=idx),
                    "shipped_at": None,
                    "refunded_at": None,
                    "created_at": now - timedelta(hours=6, minutes=idx),
                    "updated_at": now - timedelta(hours=6, minutes=idx),
                }
            )
        order_ids = list(db.execute(insert(Order).returning(Order.id), order_rows).scalars().all())

        order_item_rows = []
        for idx, order_id in enumerate(order_ids):
            sku_specs = [
                {"spec_name": "颜色", "spec_value": f"颜色{idx % 10}"},
                {"spec_name": "容量", "spec_value": f"{64 + (idx % 5) * 64}G"},
            ]
            order_item_rows.append(
                {
                    "order_id": order_id,
                    "product_id": product_ids[idx],
                    "sku_id": sku_ids[idx],
                    "product_name": f"{prefix}商品{idx:04d}",
                    "sku_code": f"{prefix}SKU{idx:04d}",
                    "sku_image": None,
                    "sku_specs": sku_specs,
                    "unit_price": 99.0 + (idx % 7),
                    "quantity": 1,
                    "subtotal": 99.0 + (idx % 7),
                    "created_at": now - timedelta(hours=6, minutes=idx),
                    "updated_at": now - timedelta(hours=6, minutes=idx),
                }
            )
        order_item_ids = list(db.execute(insert(OrderItem).returning(OrderItem.id), order_item_rows).scalars().all())

        review_rows = []
        for idx, order_item_id in enumerate(order_item_ids):
            review_rows.append(
                {
                    "product_id": product_ids[idx],
                    "order_id": order_ids[idx],
                    "order_item_id": order_item_id,
                    "customer_id": review_customer_ids[idx],
                    "rating": 3 + (idx % 3),
                    "content": f"{prefix}评论内容{idx:04d}",
                    "images": [],
                    "is_anonymous": False,
                    "status": ReviewStatus.published,
                    "like_count": likes_per_review,
                    "created_at": now - timedelta(hours=3, minutes=idx),
                    "updated_at": now - timedelta(hours=3, minutes=idx),
                }
            )
        review_ids = list(db.execute(insert(ProductReview).returning(ProductReview.id), review_rows).scalars().all())

        feedback_rows = []
        feedback_types = [FeedbackType.suggestion, FeedbackType.bug, FeedbackType.other]
        feedback_statuses = [FeedbackStatus.submitted, FeedbackStatus.processing, FeedbackStatus.resolved]
        for idx, customer_id in enumerate(like_customer_ids):
            feedback_rows.append(
                {
                    "customer_id": customer_id,
                    "type": feedback_types[idx % len(feedback_types)],
                    "content": f"{prefix}反馈内容{idx:05d}",
                    "images": [],
                    "contact": f"{prefix}bench{idx:05d}@example.com",
                    "status": feedback_statuses[idx % len(feedback_statuses)],
                    "created_at": now - timedelta(minutes=idx),
                    "updated_at": now - timedelta(minutes=idx),
                }
            )
        db.execute(insert(FeedbackEntry), feedback_rows)

        like_rows = []
        for idx, customer_id in enumerate(like_customer_ids):
            review_idx = idx // likes_per_review
            like_rows.append(
                {
                    "review_id": review_ids[review_idx],
                    "customer_id": customer_id,
                    "created_at": now - timedelta(minutes=idx % 600),
                }
            )
        db.execute(insert(ProductReviewLike), like_rows)

        for review_id in review_ids:
            db.execute(
                update(ProductReview).where(ProductReview.id == review_id).values(like_count=likes_per_review)
            )

        db.commit()
        return {
            "feedback_count": len(feedback_rows),
            "review_count": len(review_rows),
            "review_like_count": len(like_rows),
            "product_count": len(product_rows),
            "customer_count": len(review_customer_rows) + len(like_customer_rows),
        }
    finally:
        db.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed and benchmark admin feedback/review-like sorting with large data volume")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/api")
    parser.add_argument("--username", default="admin@example.com")
    parser.add_argument("--password", default="Admin@123456")
    parser.add_argument("--feedback-count", type=int, default=10_000)
    parser.add_argument("--review-count", type=int, default=100)
    parser.add_argument("--likes-per-review", type=int, default=100)
    parser.add_argument("--warmup-runs", type=int, default=3)
    parser.add_argument("--runs", type=int, default=15)
    parser.add_argument("--keep-data", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.review_count * args.likes_per_review != args.feedback_count:
        raise SystemExit("review_count * likes_per_review 必须等于 feedback_count，便于生成同量级点赞数据。")

    marker = f"{BENCH_PREFIX}{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_"
    cleanup_all_benchmark_data()

    try:
        seed_summary = seed_benchmark_data(
            marker,
            feedback_count=args.feedback_count,
            review_count=args.review_count,
            likes_per_review=args.likes_per_review,
        )

        headers = login(args.base_url, args.username, args.password)
        cases = [
            BenchmarkCase(
                "feedback_sort_single",
                f"{args.base_url}/feedbacks?page=1&page_size=50&keyword={marker}&sort_by=created_at&sort_order=desc",
            ),
            BenchmarkCase(
                "feedback_sort_multi",
                f"{args.base_url}/feedbacks?page=1&page_size=50&keyword={marker}&sort=status:asc,customer_id:desc,created_at:desc",
            ),
            BenchmarkCase(
                "review_likes_sort_single",
                f"{args.base_url}/review-likes?page=1&page_size=50&keyword={marker}&sort_by=created_at&sort_order=desc",
            ),
            BenchmarkCase(
                "review_likes_sort_multi",
                f"{args.base_url}/review-likes?page=1&page_size=50&keyword={marker}&sort=like_count:desc,created_at:asc",
            ),
            BenchmarkCase(
                "review_likes_sort_product_sku_spec",
                f"{args.base_url}/review-likes?page=1&page_size=50&keyword={marker}&sort=product:asc,sku:asc,spec:asc",
            ),
        ]

        results = [benchmark_case(case, headers, warmup_runs=args.warmup_runs, runs=args.runs) for case in cases]

        print("Seed summary:")
        print(json.dumps(seed_summary, ensure_ascii=False, indent=2))
        print("\nBenchmark results:")
        print(json.dumps(results, ensure_ascii=False, indent=2))
    finally:
        if not args.keep_data:
            cleanup_benchmark_data(marker)


if __name__ == "__main__":
    main()
