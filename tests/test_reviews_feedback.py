from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.models.entities import FeedbackEntry, FeedbackStatus, Order, OrderStatus, PaymentStatus, ProductReview, ProductReviewLike


def admin_headers(client: TestClient) -> dict[str, str]:
    login_resp = client.post(
        "/api/auth/login",
        json={"username": settings.default_admin_email, "password": settings.default_admin_password},
    )
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def user_headers(
    client: TestClient,
    *,
    username: str = "buyer",
    email: str = "buyer@example.com",
    phone: str = "13800000111",
    password: str = "Admin12345",
) -> dict[str, str]:
    register_resp = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "phone": phone,
            "password": password,
        },
    )
    assert register_resp.status_code == 200
    login_resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert login_resp.status_code == 200
    return {"Authorization": f"Bearer {login_resp.json()['access_token']}"}


def create_product(client: TestClient, headers: dict[str, str], *, name: str = "评价商品", slug: str = "review-product", category_code: str = "reviews-cat") -> dict:
    category_resp = client.post("/api/product-categories", json={"name": f"{name}分类", "code": category_code}, headers=headers)
    assert category_resp.status_code == 200
    product_resp = client.post(
        "/api/products",
        json={
            "category_id": category_resp.json()["id"],
            "name": name,
            "slug": slug,
            "price": "99.00",
            "stock": 10,
            "cover_image": "/uploads/products/review-cover.png",
            "images": ["/uploads/products/review-cover.png"],
            "status": "active",
        },
        headers=headers,
    )
    assert product_resp.status_code == 200
    return product_resp.json()


def create_paid_order(client: TestClient, user_auth: dict[str, str], product: dict) -> dict:
    address_resp = client.post(
        "/api/user/address",
        json={
            "contact": "测试用户",
            "phone": "13800000111",
            "province": "浙江省",
            "city": "杭州市",
            "district": "西湖区",
            "detail": "文一西路 1 号",
            "is_default": True,
        },
        headers=user_auth,
    )
    assert address_resp.status_code == 200
    order_resp = client.post(
        "/api/store/orders",
        json={"items": [{"product_id": product["id"], "sku_id": product["skus"][0]["id"], "quantity": 1}]},
        headers=user_auth,
    )
    assert order_resp.status_code == 200
    order = order_resp.json()
    session_factory = client.app.state.testing_session_factory
    with session_factory() as db:
        db_order = db.get(Order, order["id"])
        assert db_order is not None
        db_order.payment_status = PaymentStatus.success
        db_order.status = OrderStatus.paid
        db.commit()
    return order


def test_review_permission_create_like_and_list(client: TestClient) -> None:
    admin_auth = admin_headers(client)
    buyer_auth = user_headers(client)
    product = create_product(client, admin_auth)
    order = create_paid_order(client, buyer_auth, product)

    permission_resp = client.get(f"/api/store/products/{product['id']}/review-permission", headers=buyer_auth)
    assert permission_resp.status_code == 200
    permission = permission_resp.json()
    assert permission["can_review"] is True
    assert len(permission["pending_items"]) == 1

    create_resp = client.post(
        "/api/store/reviews",
        json={
            "product_id": product["id"],
            "order_id": order["id"],
            "order_item_id": permission["pending_items"][0]["order_item_id"],
            "rating": 5,
            "content": "商品很好，物流也很快",
            "images": ["/uploads/reviews/demo.png"],
            "is_anonymous": False,
        },
        headers=buyer_auth,
    )
    assert create_resp.status_code == 200
    review = create_resp.json()
    assert review["rating"] == 5
    assert review["like_count"] == 0

    list_resp = client.get(f"/api/store/products/{product['id']}/reviews?sort_by=latest", headers=buyer_auth)
    assert list_resp.status_code == 200
    listed = list_resp.json()
    assert listed["summary"]["total_reviews"] == 1
    assert listed["summary"]["average_rating"] == "5.0"
    assert listed["items"][0]["id"] == review["id"]

    like_resp = client.post(f"/api/store/reviews/{review['id']}/like", headers=buyer_auth)
    assert like_resp.status_code == 200
    assert like_resp.json()["liked"] is True
    assert like_resp.json()["like_count"] == 1

    second_like_resp = client.post(f"/api/store/reviews/{review['id']}/like", headers=buyer_auth)
    assert second_like_resp.status_code == 200
    assert second_like_resp.json()["liked"] is False
    assert second_like_resp.json()["like_count"] == 0


def test_feedback_submit_and_storefront_uploads(client: TestClient) -> None:
    buyer_auth = user_headers(client)
    png_payload = (
        b"\x89PNG\r\n\x1a\n"
        b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
        b"\x00\x00\x00\x0cIDAT\x08\xd7c\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef"
        b"\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    review_upload_resp = client.post(
        "/api/store/uploads/review-image",
        files={"file": ("review.png", png_payload, "image/png")},
        headers=buyer_auth,
    )
    assert review_upload_resp.status_code == 200
    review_image_url = review_upload_resp.json()["data"]["image_url"]
    assert review_image_url.startswith("/uploads/reviews/")

    feedback_upload_resp = client.post(
        "/api/store/uploads/feedback-image",
        files={"file": ("feedback.png", png_payload, "image/png")},
        headers=buyer_auth,
    )
    assert feedback_upload_resp.status_code == 200
    feedback_image_url = feedback_upload_resp.json()["data"]["image_url"]
    assert feedback_image_url.startswith("/uploads/feedback/")

    after_sale_upload_resp = client.post(
        "/api/store/uploads/after-sale-image",
        files={"file": ("after-sale.png", png_payload, "image/png")},
        headers=buyer_auth,
    )
    assert after_sale_upload_resp.status_code == 200
    after_sale_image_url = after_sale_upload_resp.json()["data"]["image_url"]
    assert after_sale_image_url.startswith("/uploads/after-sales/")

    feedback_resp = client.post(
        "/api/store/feedbacks",
        json={
            "type": "bug",
            "content": "搜索结果页切换筛选时会闪退",
            "images": [feedback_image_url],
            "contact": "buyer@example.com",
        },
        headers=buyer_auth,
    )
    assert feedback_resp.status_code == 200
    feedback = feedback_resp.json()
    assert feedback["type"] == "bug"
    assert feedback["status"] == "submitted"
    assert feedback["images"] == [feedback_image_url]


def test_admin_review_and_feedback_management(client: TestClient) -> None:
    admin_auth = admin_headers(client)
    buyer_auth = user_headers(client)
    product = create_product(client, admin_auth)
    order = create_paid_order(client, buyer_auth, product)

    permission = client.get(f"/api/store/products/{product['id']}/review-permission", headers=buyer_auth).json()
    review_resp = client.post(
        "/api/store/reviews",
        json={
            "product_id": product["id"],
            "order_id": order["id"],
            "order_item_id": permission["pending_items"][0]["order_item_id"],
            "rating": 4,
            "content": "客服回复很及时，但包装还有改进空间",
            "images": [],
            "is_anonymous": True,
        },
        headers=buyer_auth,
    )
    assert review_resp.status_code == 200
    review_id = review_resp.json()["id"]

    feedback_resp = client.post(
        "/api/store/feedbacks",
        json={"type": "suggestion", "content": "建议个人中心增加更多售后入口", "images": [], "contact": "13800000111"},
        headers=buyer_auth,
    )
    assert feedback_resp.status_code == 200
    feedback_id = feedback_resp.json()["id"]

    admin_reviews_resp = client.get("/api/reviews?keyword=包装", headers=admin_auth)
    assert admin_reviews_resp.status_code == 200
    admin_reviews = admin_reviews_resp.json()
    assert admin_reviews["total"] >= 1
    assert any(item["id"] == review_id for item in admin_reviews["items"])

    hide_review_resp = client.patch(f"/api/reviews/{review_id}", json={"status": "hidden"}, headers=admin_auth)
    assert hide_review_resp.status_code == 200
    assert hide_review_resp.json()["status"] == "hidden"

    admin_feedbacks_resp = client.get("/api/feedbacks?feedback_type=suggestion", headers=admin_auth)
    assert admin_feedbacks_resp.status_code == 200
    admin_feedbacks = admin_feedbacks_resp.json()
    assert admin_feedbacks["total"] >= 1
    assert any(item["id"] == feedback_id for item in admin_feedbacks["items"])

    resolve_feedback_resp = client.patch(f"/api/feedbacks/{feedback_id}", json={"status": "resolved"}, headers=admin_auth)
    assert resolve_feedback_resp.status_code == 200
    assert resolve_feedback_resp.json()["status"] == "resolved"


def test_admin_feedback_sorting_supports_single_and_multi_field(client: TestClient) -> None:
    admin_auth = admin_headers(client)
    buyer1_auth = user_headers(client, username="feedback_a", email="feedback_a@example.com", phone="13800000121")
    buyer2_auth = user_headers(client, username="feedback_b", email="feedback_b@example.com", phone="13800000122")

    first_feedback = client.post(
        "/api/store/feedbacks",
        json={"type": "suggestion", "content": "建议补充收藏筛选", "images": [], "contact": "feedback_a@example.com"},
        headers=buyer1_auth,
    )
    second_feedback = client.post(
        "/api/store/feedbacks",
        json={"type": "bug", "content": "评价页切换时闪烁", "images": [], "contact": "feedback_b@example.com"},
        headers=buyer2_auth,
    )
    third_feedback = client.post(
        "/api/store/feedbacks",
        json={"type": "other", "content": "希望增加夜间模式", "images": [], "contact": "feedback_a@example.com"},
        headers=buyer1_auth,
    )
    assert first_feedback.status_code == 200
    assert second_feedback.status_code == 200
    assert third_feedback.status_code == 200

    first_feedback_id = first_feedback.json()["id"]
    second_feedback_id = second_feedback.json()["id"]
    third_feedback_id = third_feedback.json()["id"]
    session_factory = client.app.state.testing_session_factory
    base_time = datetime(2026, 5, 11, 9, 0, tzinfo=timezone.utc)
    with session_factory() as db:
        feedback_entries = db.scalars(
            select(FeedbackEntry).where(FeedbackEntry.id.in_([first_feedback_id, second_feedback_id, third_feedback_id]))
        ).all()
        feedback_map = {entry.id: entry for entry in feedback_entries}
        feedback_map[first_feedback_id].status = FeedbackStatus.submitted
        feedback_map[first_feedback_id].created_at = base_time + timedelta(minutes=5)
        feedback_map[second_feedback_id].status = FeedbackStatus.processing
        feedback_map[second_feedback_id].created_at = base_time + timedelta(minutes=15)
        feedback_map[third_feedback_id].status = FeedbackStatus.processing
        feedback_map[third_feedback_id].created_at = base_time + timedelta(minutes=10)
        db.commit()

    by_type_resp = client.get("/api/feedbacks?sort_by=type&sort_order=asc", headers=admin_auth)
    assert by_type_resp.status_code == 200
    by_type_ids = [item["id"] for item in by_type_resp.json()["items"][:3]]
    assert by_type_ids == [second_feedback_id, third_feedback_id, first_feedback_id]

    multi_sort_resp = client.get("/api/feedbacks?sort=status:asc,customer_id:desc,created_at:desc", headers=admin_auth)
    assert multi_sort_resp.status_code == 200
    multi_sort_ids = [item["id"] for item in multi_sort_resp.json()["items"][:3]]
    assert multi_sort_ids == [second_feedback_id, third_feedback_id, first_feedback_id]


def test_admin_review_like_sorting_supports_single_and_multi_field(client: TestClient) -> None:
    admin_auth = admin_headers(client)
    buyer1_auth = user_headers(client, username="like_buyer_1", email="like_buyer_1@example.com", phone="13800000131")
    buyer2_auth = user_headers(client, username="like_buyer_2", email="like_buyer_2@example.com", phone="13800000132")
    buyer3_auth = user_headers(client, username="like_buyer_3", email="like_buyer_3@example.com", phone="13800000133")

    alpha_product = create_product(client, admin_auth, name="Alpha Phone", slug="alpha-phone", category_code="reviews-alpha-cat")
    beta_product = create_product(client, admin_auth, name="Beta Earbuds", slug="beta-earbuds", category_code="reviews-beta-cat")

    alpha_order = create_paid_order(client, buyer1_auth, alpha_product)
    beta_order = create_paid_order(client, buyer2_auth, beta_product)

    alpha_permission = client.get(f"/api/store/products/{alpha_product['id']}/review-permission", headers=buyer1_auth).json()
    beta_permission = client.get(f"/api/store/products/{beta_product['id']}/review-permission", headers=buyer2_auth).json()

    alpha_review_resp = client.post(
        "/api/store/reviews",
        json={
            "product_id": alpha_product["id"],
            "order_id": alpha_order["id"],
            "order_item_id": alpha_permission["pending_items"][0]["order_item_id"],
            "rating": 5,
            "content": "Alpha review content",
            "images": [],
            "is_anonymous": False,
        },
        headers=buyer1_auth,
    )
    beta_review_resp = client.post(
        "/api/store/reviews",
        json={
            "product_id": beta_product["id"],
            "order_id": beta_order["id"],
            "order_item_id": beta_permission["pending_items"][0]["order_item_id"],
            "rating": 4,
            "content": "Beta review content",
            "images": [],
            "is_anonymous": False,
        },
        headers=buyer2_auth,
    )
    assert alpha_review_resp.status_code == 200
    assert beta_review_resp.status_code == 200
    alpha_review_id = alpha_review_resp.json()["id"]
    beta_review_id = beta_review_resp.json()["id"]

    assert client.post(f"/api/store/reviews/{alpha_review_id}/like", headers=buyer2_auth).status_code == 200
    assert client.post(f"/api/store/reviews/{alpha_review_id}/like", headers=buyer3_auth).status_code == 200
    assert client.post(f"/api/store/reviews/{beta_review_id}/like", headers=buyer1_auth).status_code == 200

    session_factory = client.app.state.testing_session_factory
    base_time = datetime(2026, 5, 11, 10, 0, tzinfo=timezone.utc)
    with session_factory() as db:
        reviews = db.scalars(select(ProductReview).where(ProductReview.id.in_([alpha_review_id, beta_review_id]))).all()
        review_map = {review.id: review for review in reviews}
        review_map[alpha_review_id].order_item.sku_specs = [{"spec_name": "Color", "spec_value": "Black"}]
        review_map[beta_review_id].order_item.sku_specs = [{"spec_name": "Color", "spec_value": "White"}]

        like_entries = db.scalars(select(ProductReviewLike).where(ProductReviewLike.review_id.in_([alpha_review_id, beta_review_id]))).all()
        alpha_like_entries = sorted((item for item in like_entries if item.review_id == alpha_review_id), key=lambda item: item.customer_id)
        beta_like_entries = [item for item in like_entries if item.review_id == beta_review_id]
        if alpha_like_entries:
            alpha_like_entries[0].created_at = base_time + timedelta(minutes=2)
        if len(alpha_like_entries) > 1:
            alpha_like_entries[1].created_at = base_time + timedelta(minutes=3)
        for like_entry in beta_like_entries:
            like_entry.created_at = base_time + timedelta(minutes=1)
        db.commit()

    multi_sort_resp = client.get("/api/review-likes?sort=like_count:desc,created_at:asc", headers=admin_auth)
    assert multi_sort_resp.status_code == 200
    items = multi_sort_resp.json()["items"][:3]
    assert [item["review_id"] for item in items] == [alpha_review_id, alpha_review_id, beta_review_id]
    assert items[0]["created_at"] < items[1]["created_at"]

    by_customer_resp = client.get("/api/review-likes?sort_by=customer_id&sort_order=asc", headers=admin_auth)
    assert by_customer_resp.status_code == 200
    by_customer_items = by_customer_resp.json()["items"][:3]
    assert [item["customer_id"] for item in by_customer_items] == sorted(item["customer_id"] for item in by_customer_items)

    by_spec_resp = client.get("/api/review-likes?sort_by=spec&sort_order=asc", headers=admin_auth)
    assert by_spec_resp.status_code == 200
    by_spec_items = by_spec_resp.json()["items"][:3]
    assert [item["product_name"] for item in by_spec_items] == ["Alpha Phone", "Alpha Phone", "Beta Earbuds"]
