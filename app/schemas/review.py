from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.entities import FeedbackStatus, FeedbackType, ReviewStatus
from app.services.object_storage import normalize_public_asset_url


def _normalize_asset_list(value: object) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise TypeError("images must be a list")
    normalized: list[str] = []
    for item in value:
        normalized_url = normalize_public_asset_url(item if isinstance(item, str) else None)
        if normalized_url:
            normalized.append(normalized_url)
    return normalized


class ReviewAuthor(BaseModel):
    nickname: str
    avatar_url: str | None = None

    @field_validator("avatar_url", mode="before")
    @classmethod
    def normalize_avatar(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)


class ReviewImageUploadData(BaseModel):
    image_url: str

    @field_validator("image_url", mode="before")
    @classmethod
    def normalize_image_url(cls, value: object) -> str:
        normalized = normalize_public_asset_url(value if isinstance(value, str) else None)
        if not normalized:
            raise ValueError("image_url is required")
        return normalized


class ReviewImageUploadResponse(BaseModel):
    code: int = 0
    message: str = "ok"
    data: ReviewImageUploadData


class ReviewPermissionItem(BaseModel):
    order_id: int
    order_item_id: int
    order_no: str
    sku_label: str | None = None
    product_name: str
    product_image: str | None = None

    @field_validator("product_image", mode="before")
    @classmethod
    def normalize_product_image(cls, value: object) -> str | None:
        return normalize_public_asset_url(value if isinstance(value, str) else None)


class ReviewPermissionResponse(BaseModel):
    can_review: bool
    pending_items: list[ReviewPermissionItem] = Field(default_factory=list)


class ProductReviewCreateRequest(BaseModel):
    product_id: int
    order_id: int
    order_item_id: int
    rating: int = Field(ge=1, le=5)
    content: str = Field(min_length=1, max_length=1000)
    images: list[str] = Field(default_factory=list, max_length=6)
    is_anonymous: bool = False

    @field_validator("content", mode="before")
    @classmethod
    def normalize_content(cls, value: object) -> str:
        if not isinstance(value, str):
            raise TypeError("content must be a string")
        normalized = value.strip()
        if not normalized:
            raise ValueError("content cannot be empty")
        return normalized

    @field_validator("images", mode="before")
    @classmethod
    def normalize_images(cls, value: object) -> list[str]:
        normalized = _normalize_asset_list(value)
        return normalized[:6]


class ReviewSummaryBreakdownItem(BaseModel):
    star: int
    count: int
    percentage: Decimal


class ReviewSummary(BaseModel):
    average_rating: Decimal
    total_reviews: int
    latest_count: int
    breakdown: list[ReviewSummaryBreakdownItem]


class ProductReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    order_id: int
    order_item_id: int
    rating: int
    content: str
    images: list[str] = Field(default_factory=list)
    is_anonymous: bool
    status: ReviewStatus
    like_count: int
    liked: bool = False
    created_at: datetime
    author: ReviewAuthor

    @field_validator("images", mode="before")
    @classmethod
    def normalize_response_images(cls, value: object) -> list[str]:
        return _normalize_asset_list(value)


class ProductReviewListResponse(BaseModel):
    items: list[ProductReviewResponse]
    total: int
    page: int
    page_size: int
    sort_by: str
    summary: ReviewSummary


class ReviewLikeToggleResponse(BaseModel):
    review_id: int
    liked: bool
    like_count: int


class FeedbackSubmitRequest(BaseModel):
    type: FeedbackType
    content: str = Field(min_length=1, max_length=1000)
    images: list[str] = Field(default_factory=list, max_length=6)
    contact: str | None = Field(default=None, max_length=255)

    @field_validator("content", mode="before")
    @classmethod
    def normalize_feedback_content(cls, value: object) -> str:
        if not isinstance(value, str):
            raise TypeError("content must be a string")
        normalized = value.strip()
        if not normalized:
            raise ValueError("content cannot be empty")
        return normalized

    @field_validator("contact", mode="before")
    @classmethod
    def normalize_contact(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise TypeError("contact must be a string")
        normalized = value.strip()
        return normalized or None

    @field_validator("images", mode="before")
    @classmethod
    def normalize_feedback_images(cls, value: object) -> list[str]:
        normalized = _normalize_asset_list(value)
        return normalized[:6]


class FeedbackEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: FeedbackType
    content: str
    images: list[str] = Field(default_factory=list)
    contact: str | None = None
    status: FeedbackStatus
    created_at: datetime

    @field_validator("images", mode="before")
    @classmethod
    def normalize_feedback_entry_images(cls, value: object) -> list[str]:
        return _normalize_asset_list(value)


class ReviewStatsSnapshot(BaseModel):
    average_rating: Decimal = Decimal("0.0")
    total_reviews: int = 0


class AdminReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_name: str
    order_id: int
    order_no: str
    order_item_id: int
    rating: int
    content: str
    images: list[str] = Field(default_factory=list)
    is_anonymous: bool
    status: ReviewStatus
    like_count: int
    customer_id: int
    customer_name: str
    customer_account: str | None = None
    created_at: datetime

    @field_validator("images", mode="before")
    @classmethod
    def normalize_admin_review_images(cls, value: object) -> list[str]:
        return _normalize_asset_list(value)


class AdminReviewUpdateRequest(BaseModel):
    status: ReviewStatus


class AdminFeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    customer_name: str
    customer_account: str | None = None
    type: FeedbackType
    content: str
    images: list[str] = Field(default_factory=list)
    contact: str | None = None
    status: FeedbackStatus
    created_at: datetime

    @field_validator("images", mode="before")
    @classmethod
    def normalize_admin_feedback_images(cls, value: object) -> list[str]:
        return _normalize_asset_list(value)


class AdminFeedbackUpdateRequest(BaseModel):
    status: FeedbackStatus


class AdminReviewLikeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    review_id: int
    review_content: str
    like_count: int
    customer_id: int
    customer_name: str
    customer_account: str | None = None
    product_id: int
    product_name: str
    sku_id: int | None = None
    sku_code: str | None = None
    spec_summary: str | None = None
    created_at: datetime
