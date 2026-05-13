from __future__ import annotations

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Index, Integer, Numeric, String, Table, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.db.base import Base

json_type = JSON().with_variant(JSONB, "postgresql")


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class UserStatus(str, enum.Enum):
    active = "active"
    disabled = "disabled"


class ProductStatus(str, enum.Enum):
    draft = "draft"
    active = "active"
    archived = "archived"


class ProductExchangePriceType(str, enum.Enum):
    money = "money"
    points = "points"
    money_points = "money_points"


class OrderStatus(str, enum.Enum):
    pending = "pending"
    paid = "paid"
    shipped = "shipped"
    completed = "completed"
    closed = "closed"
    refunding = "refunding"
    refunded = "refunded"


class PaymentStatus(str, enum.Enum):
    pending = "pending"
    success = "success"
    failed = "failed"
    refund = "refund"


class ShippingStatus(str, enum.Enum):
    unshipped = "unshipped"
    shipped = "shipped"
    received = "received"


class CartItemStatus(str, enum.Enum):
    cart = "cart"
    checked_out = "checked_out"


class FreightBillingType(str, enum.Enum):
    by_piece = "by_piece"
    by_weight = "by_weight"


class PaymentChannel(str, enum.Enum):
    wechat_pay = "wechat_pay"
    alipay = "alipay"
    bank_card = "bank_card"


class OrderBusinessType(str, enum.Enum):
    normal = "normal"
    points_exchange = "points_exchange"


class CouponTemplateType(str, enum.Enum):
    discount = "discount"
    rate = "rate"
    fixed = "fixed"


class CouponGoodsScope(str, enum.Enum):
    all = "all"
    category = "category"
    products = "products"


class SeckillStatus(str, enum.Enum):
    upcoming = "upcoming"
    ongoing = "ongoing"
    ended = "ended"


class UserCouponStatus(str, enum.Enum):
    available = "available"
    used = "used"
    expired = "expired"


class PageStatus(str, enum.Enum):
    draft = "draft"
    published = "published"
    archived = "archived"


class ReviewStatus(str, enum.Enum):
    published = "published"
    hidden = "hidden"


class FeedbackType(str, enum.Enum):
    suggestion = "suggestion"
    bug = "bug"
    other = "other"


class FeedbackStatus(str, enum.Enum):
    submitted = "submitted"
    processing = "processing"
    resolved = "resolved"


class RiskFlag(str, enum.Enum):
    normal = "normal"
    whitelist = "whitelist"
    suspicious = "suspicious"
    blacklist = "blacklist"


class AfterSaleType(str, enum.Enum):
    refund_only = "refund_only"
    return_refund = "return_refund"
    exchange = "exchange"
    reship = "reship"
    repair = "repair"
    price_guarantee = "price_guarantee"
    compensation = "compensation"


class AfterSaleStatus(str, enum.Enum):
    applied = "applied"
    approved = "approved"
    wait_return = "wait_return"
    returned = "returned"
    checking = "checking"
    finished = "finished"
    rejected = "rejected"
    closed = "closed"


class ReturnStatus(str, enum.Enum):
    pending = "pending"
    in_transit = "in_transit"
    signed = "signed"
    exception = "exception"


class AfterSaleEvidenceType(str, enum.Enum):
    image = "image"
    video = "video"


class RefundRecordStatus(str, enum.Enum):
    pending = "pending"
    success = "success"
    failed = "failed"


class CustomerServiceConversationStatus(str, enum.Enum):
    active = "active"
    closed = "closed"


class CustomerServiceSenderType(str, enum.Enum):
    customer = "customer"
    staff = "staff"


class CustomerServiceMessageType(str, enum.Enum):
    text = "text"
    image = "image"


user_role = Table(
    "user_role",
    Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
)

role_permission = Table(
    "role_permission",
    Base.metadata,
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
)


class Role(TimestampMixin, Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    users: Mapped[list["User"]] = relationship(secondary=user_role, back_populates="roles")
    permissions: Mapped[list["Permission"]] = relationship(secondary=role_permission, back_populates="roles")


class Permission(TimestampMixin, Base):
    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    roles: Mapped[list[Role]] = relationship(secondary=role_permission, back_populates="permissions")


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[UserStatus] = mapped_column(Enum(UserStatus), default=UserStatus.active, nullable=False)
    risk_flag: Mapped[RiskFlag] = mapped_column(
        Enum(RiskFlag), default=RiskFlag.normal, server_default=RiskFlag.normal.value, nullable=False
    )
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    roles: Mapped[list[Role]] = relationship(secondary=user_role, back_populates="users")
    security_policy: Mapped["UserSecurityPolicy | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    orders: Mapped[list["Order"]] = relationship(back_populates="manager")
    pages: Mapped[list["Page"]] = relationship(back_populates="creator")
    page_templates: Mapped[list["PageTemplate"]] = relationship(back_populates="creator")
    assigned_cs_conversations: Mapped[list["CustomerServiceConversation"]] = relationship(back_populates="assigned_user")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="actor")
    handled_after_sales: Mapped[list["AfterSale"]] = relationship(back_populates="handler")

    @property
    def permissions(self) -> list[Permission]:
        permission_map: dict[str, Permission] = {}
        for role in self.roles:
            for permission in role.permissions:
                permission_map[permission.code] = permission
        return [permission_map[code] for code in sorted(permission_map)]


class UserSecurityPolicy(TimestampMixin, Base):
    __tablename__ = "user_security_policies"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    password_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    user: Mapped[User] = relationship(back_populates="security_policy")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("idx_audit_logs_target", "target_type", "target_id"),
        Index("idx_audit_logs_actor_created_at", "actor_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    actor_username: Mapped[str | None] = mapped_column(String(50))
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    target_type: Mapped[str] = mapped_column(String(100), nullable=False)
    target_id: Mapped[str | None] = mapped_column(String(100))
    ip_address: Mapped[str | None] = mapped_column(String(64))
    reason: Mapped[str | None] = mapped_column(String(255))
    detail: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    actor: Mapped[User | None] = relationship(back_populates="audit_logs")


class MemberLevel(TimestampMixin, Base):
    __tablename__ = "member_levels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    icon: Mapped[str | None] = mapped_column(String(255))
    min_points: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    customers: Mapped[list["Customer"]] = relationship(back_populates="member_level")


class Customer(TimestampMixin, Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(30), index=True)
    tags: Mapped[list[str] | None] = mapped_column(json_type)
    points: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False, comment="可用积分余额")
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    member_level_id: Mapped[int | None] = mapped_column(ForeignKey("member_levels.id", ondelete="SET NULL"))
    risk_flag: Mapped[RiskFlag] = mapped_column(
        Enum(RiskFlag), default=RiskFlag.normal, server_default=RiskFlag.normal.value, nullable=False
    )
    orders: Mapped[list["Order"]] = relationship(back_populates="customer")
    cart_items: Mapped[list["CartItem"]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    favorite_items: Mapped[list["FavoriteItem"]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    points_records: Mapped[list["PointsRecord"]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    cs_conversations: Mapped[list["CustomerServiceConversation"]] = relationship(back_populates="customer")
    member_level: Mapped[MemberLevel | None] = relationship(back_populates="customers")
    addresses: Mapped[list["UserAddress"]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    product_reviews: Mapped[list["ProductReview"]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    review_likes: Mapped[list["ProductReviewLike"]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    feedback_entries: Mapped[list["FeedbackEntry"]] = relationship(back_populates="customer", cascade="all, delete-orphan")
    after_sales: Mapped[list["AfterSale"]] = relationship(back_populates="customer", cascade="all, delete-orphan")


class TagLibrary(TimestampMixin, Base):
    __tablename__ = "tag_libraries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    color: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))


class Announcement(TimestampMixin, Base):
    __tablename__ = "announcements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)


class CustomerServiceConversation(TimestampMixin, Base):
    __tablename__ = "cs_conversations"
    __table_args__ = (
        Index("idx_cs_conversations_status_last_message_at", "status", "last_message_at"),
        Index("idx_cs_conversations_visitor_identifier", "visitor_identifier"),
        Index("idx_cs_conversations_assigned_to", "assigned_to"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id", ondelete="SET NULL"))
    visitor_identifier: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[CustomerServiceConversationStatus] = mapped_column(
        Enum(CustomerServiceConversationStatus), default=CustomerServiceConversationStatus.active, nullable=False
    )
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    unread_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    customer: Mapped[Customer | None] = relationship(back_populates="cs_conversations")
    assigned_user: Mapped[User | None] = relationship(back_populates="assigned_cs_conversations")
    messages: Mapped[list["CustomerServiceMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="CustomerServiceMessage.created_at"
    )


class CustomerServiceMessage(Base):
    __tablename__ = "cs_messages"
    __table_args__ = (
        Index("idx_cs_messages_conversation_id_created_at", "conversation_id", "created_at"),
        Index("idx_cs_messages_conversation_id_is_read", "conversation_id", "is_read"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("cs_conversations.id", ondelete="CASCADE"), nullable=False)
    sender_type: Mapped[CustomerServiceSenderType] = mapped_column(Enum(CustomerServiceSenderType), nullable=False)
    sender_id: Mapped[int | None] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    message_type: Mapped[CustomerServiceMessageType] = mapped_column(
        Enum(CustomerServiceMessageType), default=CustomerServiceMessageType.text, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    conversation: Mapped[CustomerServiceConversation] = relationship(back_populates="messages")


class CustomerServiceSetting(TimestampMixin, Base):
    __tablename__ = "cs_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    working_hours: Mapped[str] = mapped_column(String(255), default="09:00-18:00", nullable=False)
    welcome_message: Mapped[str] = mapped_column(
        Text, default="您好，欢迎来到在线客服，我们会尽快回复您。", nullable=False
    )
    offline_message: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class PagePreviewSetting(TimestampMixin, Base):
    __tablename__ = "page_preview_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    h5_base_url: Mapped[str | None] = mapped_column(String(255))
    preview_token_ttl_seconds: Mapped[int] = mapped_column(Integer, default=1800, server_default="1800", nullable=False)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class SiteSetting(TimestampMixin, Base):
    __tablename__ = "site_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    theme_config: Mapped[dict[str, Any]] = mapped_column(json_type, nullable=False, default=dict)
    app_shell_config: Mapped[dict[str, Any]] = mapped_column(json_type, nullable=False, default=dict)
    default_navigation: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    route_bindings: Mapped[list[dict[str, Any]]] = mapped_column(json_type, nullable=False, default=list)
    legal_documents: Mapped[dict[str, Any]] = mapped_column(json_type, nullable=False, default=dict)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class PointsExchangeSetting(TimestampMixin, Base):
    __tablename__ = "points_exchange_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    rules_text: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class PointsRecord(Base):
    __tablename__ = "points_records"
    __table_args__ = (Index("idx_customer_id_created_at", "customer_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    points_change: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_after: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    customer: Mapped[Customer] = relationship(back_populates="points_records")


class PointsRule(Base):
    __tablename__ = "points_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rule_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    rule_value: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class PointsExchangeVisit(Base):
    __tablename__ = "points_exchange_visits"
    __table_args__ = (
        Index("idx_points_exchange_visits_product_created_at", "product_id", "created_at"),
        Index("idx_points_exchange_visits_customer_created_at", "customer_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ProductCategory(TimestampMixin, Base):
    __tablename__ = "product_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("product_categories.id", ondelete="SET NULL"), index=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    parent: Mapped["ProductCategory | None"] = relationship(remote_side="ProductCategory.id", back_populates="children")
    children: Mapped[list["ProductCategory"]] = relationship(back_populates="parent")
    products: Mapped[list["Product"]] = relationship(back_populates="category")


class Product(TimestampMixin, Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("product_categories.id", ondelete="SET NULL"))
    freight_template_id: Mapped[int | None] = mapped_column(ForeignKey("freight_templates.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    subtitle: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    market_price: Mapped[float | None] = mapped_column(Numeric(12, 2))
    weight: Mapped[float] = mapped_column(Numeric(12, 2), default=0, server_default="0", nullable=False)
    stock: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sales_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cover_image: Mapped[str | None] = mapped_column(String(500))
    images: Mapped[list[str] | None] = mapped_column(json_type)
    status: Mapped[ProductStatus] = mapped_column(Enum(ProductStatus), default=ProductStatus.draft, nullable=False)
    is_points_exchange_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    points_exchange_price_type: Mapped[ProductExchangePriceType] = mapped_column(
        Enum(ProductExchangePriceType),
        default=ProductExchangePriceType.money,
        server_default=ProductExchangePriceType.money.value,
        nullable=False,
    )
    points_exchange_points: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    points_exchange_cash_amount: Mapped[float] = mapped_column(
        Numeric(12, 2), default=0, server_default="0", nullable=False
    )
    points_exchange_stock: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    points_exchange_sold_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    points_exchange_user_limit: Mapped[int | None] = mapped_column(Integer)
    points_exchange_daily_limit: Mapped[int | None] = mapped_column(Integer)
    points_exchange_weekly_limit: Mapped[int | None] = mapped_column(Integer)
    points_exchange_sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    points_exchange_description: Mapped[str | None] = mapped_column(Text)
    points_exchange_recommend: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    points_exchange_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    points_exchange_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    category: Mapped[ProductCategory | None] = relationship(back_populates="products")
    specs: Mapped[list["ProductSpec"]] = relationship(back_populates="product", cascade="all, delete-orphan")
    skus: Mapped[list["ProductSku"]] = relationship(back_populates="product", cascade="all, delete-orphan")
    cart_items: Mapped[list["CartItem"]] = relationship(back_populates="product")
    favorite_items: Mapped[list["FavoriteItem"]] = relationship(back_populates="product")
    order_items: Mapped[list["OrderItem"]] = relationship(back_populates="product")
    seckill_activities: Mapped[list["Seckill"]] = relationship(back_populates="product")
    reviews: Mapped[list["ProductReview"]] = relationship(back_populates="product", cascade="all, delete-orphan")


class ProductSpec(TimestampMixin, Base):
    __tablename__ = "product_specs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    product: Mapped[Product] = relationship(back_populates="specs")
    values: Mapped[list["ProductSpecValue"]] = relationship(back_populates="spec", cascade="all, delete-orphan")


class ProductSpecValue(TimestampMixin, Base):
    __tablename__ = "product_spec_values"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    spec_id: Mapped[int] = mapped_column(ForeignKey("product_specs.id", ondelete="CASCADE"), nullable=False, index=True)
    value: Mapped[str] = mapped_column(String(100), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    spec: Mapped[ProductSpec] = relationship(back_populates="values")
    sku_links: Mapped[list["ProductSkuValue"]] = relationship(back_populates="spec_value", cascade="all, delete-orphan")


class ProductSku(TimestampMixin, Base):
    __tablename__ = "product_skus"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    sku_code: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    title: Mapped[str | None] = mapped_column(String(255))
    price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    market_price: Mapped[float | None] = mapped_column(Numeric(12, 2))
    stock: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    image: Mapped[str | None] = mapped_column(String(500))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    product: Mapped[Product] = relationship(back_populates="skus")
    value_links: Mapped[list["ProductSkuValue"]] = relationship(back_populates="sku", cascade="all, delete-orphan")
    cart_items: Mapped[list["CartItem"]] = relationship(back_populates="sku")
    favorite_items: Mapped[list["FavoriteItem"]] = relationship(back_populates="sku")
    order_items: Mapped[list["OrderItem"]] = relationship(back_populates="sku")
    seckill_activities: Mapped[list["Seckill"]] = relationship(back_populates="sku")


class ProductSkuValue(Base):
    __tablename__ = "product_sku_values"

    sku_id: Mapped[int] = mapped_column(ForeignKey("product_skus.id", ondelete="CASCADE"), primary_key=True)
    spec_value_id: Mapped[int] = mapped_column(ForeignKey("product_spec_values.id", ondelete="CASCADE"), primary_key=True)
    sku: Mapped[ProductSku] = relationship(back_populates="value_links")
    spec_value: Mapped[ProductSpecValue] = relationship(back_populates="sku_links")


class CartItem(TimestampMixin, Base):
    __tablename__ = "cart_items"
    __table_args__ = (
        Index("idx_cart_items_customer_status_updated_at", "customer_id", "status", "updated_at"),
        Index("idx_cart_items_customer_product_sku_status", "customer_id", "product_id", "sku_id", "status", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    sku_id: Mapped[int] = mapped_column(ForeignKey("product_skus.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    status: Mapped[CartItemStatus] = mapped_column(Enum(CartItemStatus), default=CartItemStatus.cart, nullable=False, index=True)
    checkout_order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"), index=True)
    customer: Mapped[Customer] = relationship(back_populates="cart_items")
    product: Mapped[Product] = relationship(back_populates="cart_items")
    sku: Mapped[ProductSku] = relationship(back_populates="cart_items")


class FavoriteItem(TimestampMixin, Base):
    __tablename__ = "favorite_items"
    __table_args__ = (
        Index("idx_favorite_items_customer_updated_at", "customer_id", "updated_at"),
        Index("idx_favorite_items_customer_product_sku", "customer_id", "product_id", "sku_id", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    sku_id: Mapped[int] = mapped_column(ForeignKey("product_skus.id", ondelete="CASCADE"), nullable=False, index=True)
    customer: Mapped[Customer] = relationship(back_populates="favorite_items")
    product: Mapped[Product] = relationship(back_populates="favorite_items")
    sku: Mapped[ProductSku] = relationship(back_populates="favorite_items")


class Promotion(TimestampMixin, Base):
    __tablename__ = "promotions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    discount_type: Mapped[str] = mapped_column(String(50), default="fixed", nullable=False)
    discount_value: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    orders: Mapped[list["Order"]] = relationship(back_populates="promotion")


class CouponTemplate(TimestampMixin, Base):
    __tablename__ = "coupon_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[CouponTemplateType] = mapped_column(Enum(CouponTemplateType), nullable=False)
    value: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    min_order_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    valid_days: Mapped[int] = mapped_column(Integer, nullable=False)
    total_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    issued_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    used_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    per_user_limit: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    goods_scope: Mapped[CouponGoodsScope] = mapped_column(
        Enum(CouponGoodsScope), default=CouponGoodsScope.all, nullable=False
    )
    scope_detail: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    description: Mapped[str | None] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    user_coupons: Mapped[list["UserCoupon"]] = relationship(back_populates="template")
    after_sales: Mapped[list["AfterSale"]] = relationship(back_populates="coupon_template")


class UserCoupon(TimestampMixin, Base):
    __tablename__ = "user_coupons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("coupon_templates.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[UserCouponStatus] = mapped_column(Enum(UserCouponStatus), default=UserCouponStatus.available, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    template: Mapped[CouponTemplate] = relationship(back_populates="user_coupons")
    customer: Mapped[Customer] = relationship()
    order: Mapped["Order | None"] = relationship(back_populates="user_coupon", foreign_keys="Order.user_coupon_id")


class Seckill(TimestampMixin, Base):
    __tablename__ = "seckills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    sku_id: Mapped[int] = mapped_column(ForeignKey("product_skus.id", ondelete="CASCADE"), nullable=False, index=True)
    seckill_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    stock: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sold: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    limit_per_user: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[SeckillStatus] = mapped_column(Enum(SeckillStatus), default=SeckillStatus.upcoming, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    product: Mapped[Product] = relationship(back_populates="seckill_activities")
    sku: Mapped[ProductSku] = relationship(back_populates="seckill_activities")
    orders: Mapped[list["Order"]] = relationship(back_populates="seckill")


class Order(TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        Index("idx_orders_customer_id", "customer_id"),
        Index("idx_orders_user_id", "user_id"),
        Index("idx_orders_status", "status"),
        Index("idx_orders_order_no", "order_no"),
        Index("idx_orders_business_type_created_at", "business_type", "created_at"),
        Index("idx_orders_customer_status_id", "customer_id", "status", "id"),
        Index("idx_orders_status_payment_status_created_at", "status", "payment_status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_no: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    promotion_id: Mapped[int | None] = mapped_column(ForeignKey("promotions.id", ondelete="SET NULL"))
    user_coupon_id: Mapped[int | None] = mapped_column(ForeignKey("user_coupons.id", ondelete="SET NULL"))
    seckill_id: Mapped[int | None] = mapped_column(ForeignKey("seckills.id", ondelete="SET NULL"))
    logistics_company_id: Mapped[int | None] = mapped_column(ForeignKey("logistics_companies.id", ondelete="RESTRICT"))
    ship_address_id: Mapped[int | None] = mapped_column(ForeignKey("ship_addresses.id", ondelete="RESTRICT"))
    user_address_id: Mapped[int | None] = mapped_column(ForeignKey("user_addresses.id", ondelete="SET NULL"))
    business_type: Mapped[OrderBusinessType] = mapped_column(
        Enum(OrderBusinessType),
        default=OrderBusinessType.normal,
        server_default=OrderBusinessType.normal.value,
        nullable=False,
    )
    status: Mapped[OrderStatus] = mapped_column(Enum(OrderStatus), default=OrderStatus.pending, nullable=False)
    payment_status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus), default=PaymentStatus.pending, nullable=False
    )
    shipping_status: Mapped[ShippingStatus] = mapped_column(
        Enum(ShippingStatus), default=ShippingStatus.unshipped, nullable=False
    )
    total_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    freight_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, server_default="0", nullable=False)
    discount_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    payable_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    points_amount: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    cash_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, server_default="0", nullable=False)
    remark: Mapped[str | None] = mapped_column(Text)
    tracking_number: Mapped[str | None] = mapped_column(String(128))
    is_waybill_printed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    delivery_contact: Mapped[str | None] = mapped_column(String(100))
    delivery_phone: Mapped[str | None] = mapped_column(String(30))
    delivery_province: Mapped[str | None] = mapped_column(String(50))
    delivery_city: Mapped[str | None] = mapped_column(String(50))
    delivery_district: Mapped[str | None] = mapped_column(String(50))
    delivery_detail: Mapped[str | None] = mapped_column(String(255))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    waybill_printed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    customer: Mapped[Customer] = relationship(back_populates="orders")
    manager: Mapped[User | None] = relationship(back_populates="orders")
    promotion: Mapped[Promotion | None] = relationship(back_populates="orders")
    user_coupon: Mapped[UserCoupon | None] = relationship(back_populates="order", foreign_keys=[user_coupon_id])
    seckill: Mapped[Seckill | None] = relationship(back_populates="orders")
    logistics_company: Mapped[LogisticsCompany | None] = relationship(back_populates="orders")
    ship_address: Mapped[ShipAddress | None] = relationship(back_populates="orders")
    user_address: Mapped["UserAddress | None"] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    payments: Mapped[list["Payment"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    after_sales: Mapped[list["AfterSale"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", foreign_keys="AfterSale.order_id"
    )

    @property
    def customer_name(self) -> str | None:
        return self.customer.name if self.customer is not None else None

    @property
    def customer_account(self) -> str | None:
        if self.customer is None:
            return None
        return self.customer.email or self.customer.phone or None


class OrderItem(TimestampMixin, Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    sku_id: Mapped[int | None] = mapped_column(ForeignKey("product_skus.id", ondelete="SET NULL"))
    product_name: Mapped[str] = mapped_column(String(255), nullable=False)
    sku_code: Mapped[str | None] = mapped_column(String(100))
    sku_image: Mapped[str | None] = mapped_column(String(500))
    sku_specs: Mapped[list[dict[str, Any]] | None] = mapped_column(json_type)
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    subtotal: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    order: Mapped[Order] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(back_populates="order_items")
    sku: Mapped[ProductSku | None] = relationship(back_populates="order_items")
    reviews: Mapped[list["ProductReview"]] = relationship(back_populates="order_item")
    after_sales: Mapped[list["AfterSale"]] = relationship(back_populates="order_item", cascade="all, delete-orphan")


class ReturnWarehouse(TimestampMixin, Base):
    __tablename__ = "return_warehouses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    province_code: Mapped[str | None] = mapped_column(String(20))
    city_code: Mapped[str | None] = mapped_column(String(20))
    district_code: Mapped[str | None] = mapped_column(String(20))
    province: Mapped[str | None] = mapped_column(String(50))
    city: Mapped[str | None] = mapped_column(String(50))
    district: Mapped[str | None] = mapped_column(String(50))
    detail_address: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    contact: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    after_sales: Mapped[list["AfterSale"]] = relationship(back_populates="return_warehouse")


class AfterSaleTypeConfig(TimestampMixin, Base):
    __tablename__ = "after_sale_type_configs"
    __table_args__ = (
        Index("idx_after_sale_type_configs_status", "status"),
        Index("idx_after_sale_type_configs_code_status", "code", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    applicable_categories: Mapped[list[int] | None] = mapped_column(json_type)
    validity_days: Mapped[int] = mapped_column(Integer, default=15, server_default="15", nullable=False)
    evidence_template: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    status: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)



class AfterSale(TimestampMixin, Base):
    __tablename__ = "after_sales"
    __table_args__ = (
        Index("idx_after_sales_user_status_created_at", "user_id", "status", "created_at"),
        Index("idx_after_sales_order_item_status", "order_item_id", "status"),
        Index("idx_after_sales_type_status_created_at", "type", "status", "created_at"),
        Index("idx_after_sales_customer_created_at", "user_id", "created_at"),
        Index("idx_after_sales_flow_status_created_at", "flow_status", "created_at"),
        Index("idx_after_sales_trace_id", "trace_id"),
        Index("idx_after_sales_highlight_status", "is_highlighted", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    after_sale_no: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    type: Mapped[AfterSaleType] = mapped_column(Enum(AfterSaleType), nullable=False)
    service_type_code: Mapped[str | None] = mapped_column(String(64), index=True)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    images: Mapped[list[str] | None] = mapped_column(json_type)
    status: Mapped[AfterSaleStatus] = mapped_column(
        Enum(AfterSaleStatus), default=AfterSaleStatus.applied, server_default=AfterSaleStatus.applied.value, nullable=False
    )
    flow_status: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    status_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    trace_id: Mapped[str | None] = mapped_column(String(64))
    refund_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, server_default="0", nullable=False)
    compensation_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, server_default="0", nullable=False)
    coupon_template_id: Mapped[int | None] = mapped_column(ForeignKey("coupon_templates.id", ondelete="SET NULL"))
    return_logistics_company: Mapped[str | None] = mapped_column(String(100))
    return_tracking_no: Mapped[str | None] = mapped_column(String(128))
    return_status: Mapped[ReturnStatus] = mapped_column(
        Enum(ReturnStatus), default=ReturnStatus.pending, server_default=ReturnStatus.pending.value, nullable=False
    )
    return_address_snapshot: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    return_address_token: Mapped[str | None] = mapped_column(Text)
    return_tracks: Mapped[list[dict[str, Any]] | None] = mapped_column(json_type)
    exchange_order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    exchange_tracking_no: Mapped[str | None] = mapped_column(String(128))
    handler_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    handler_note: Mapped[str | None] = mapped_column(Text)
    system_note: Mapped[str | None] = mapped_column(Text)
    risk_summary: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    tags: Mapped[list[str] | None] = mapped_column(json_type)
    is_highlighted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    return_warehouse_id: Mapped[int | None] = mapped_column(ForeignKey("return_warehouses.id", ondelete="SET NULL"))
    inspection_status: Mapped[str | None] = mapped_column(String(32))
    inspection_tracking_no: Mapped[str | None] = mapped_column(String(128))
    inspection_photos: Mapped[list[str] | None] = mapped_column(json_type)
    inspection_note: Mapped[str | None] = mapped_column(Text)
    inspection_reject_reason: Mapped[str | None] = mapped_column(Text)
    inspection_sensitive_hit: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    inspection_operator: Mapped[str | None] = mapped_column(String(100))
    inspection_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    order: Mapped[Order] = relationship(back_populates="after_sales", foreign_keys=[order_id])
    order_item: Mapped[OrderItem] = relationship(back_populates="after_sales")
    customer: Mapped[Customer] = relationship(back_populates="after_sales", foreign_keys=[user_id])
    exchange_order: Mapped[Order | None] = relationship(foreign_keys=[exchange_order_id])
    handler: Mapped[User | None] = relationship(back_populates="handled_after_sales")
    coupon_template: Mapped[CouponTemplate | None] = relationship(back_populates="after_sales")
    return_warehouse: Mapped[ReturnWarehouse | None] = relationship(back_populates="after_sales")
    logs: Mapped[list["AfterSaleLog"]] = relationship(
        back_populates="after_sale", cascade="all, delete-orphan", order_by="AfterSaleLog.created_at"
    )
    evidences: Mapped[list["AfterSaleEvidence"]] = relationship(back_populates="after_sale", cascade="all, delete-orphan")
    refund_records: Mapped[list["RefundRecord"]] = relationship(back_populates="after_sale", cascade="all, delete-orphan")


class AfterSaleLog(Base):
    __tablename__ = "after_sale_logs"
    __table_args__ = (Index("idx_after_sale_logs_after_sale_id_created_at", "after_sale_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    after_sale_id: Mapped[int] = mapped_column(ForeignKey("after_sales.id", ondelete="CASCADE"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    operator: Mapped[str] = mapped_column(String(100), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    from_flow_status: Mapped[int | None] = mapped_column(Integer)
    to_flow_status: Mapped[int | None] = mapped_column(Integer)
    duration_ms: Mapped[float | None] = mapped_column(Numeric(12, 2))
    trace_id: Mapped[str | None] = mapped_column(String(64))
    detail: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    after_sale: Mapped[AfterSale] = relationship(back_populates="logs")


class AfterSaleTransactionTrace(TimestampMixin, Base):
    __tablename__ = "after_sale_transaction_traces"
    __table_args__ = (
        Index("idx_after_sale_transaction_traces_after_sale_branch", "after_sale_id", "branch_name"),
        Index("idx_after_sale_transaction_traces_trace_branch", "trace_id", "branch_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    after_sale_id: Mapped[int] = mapped_column(ForeignKey("after_sales.id", ondelete="CASCADE"), nullable=False)
    branch_name: Mapped[str] = mapped_column(String(64), nullable=False)
    branch_status: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    rollback_log: Mapped[str | None] = mapped_column(Text)
    after_sale: Mapped[AfterSale] = relationship()


class AfterSaleEvidence(Base):
    __tablename__ = "after_sale_evidences"
    __table_args__ = (Index("idx_after_sale_evidences_after_sale_id_created_at", "after_sale_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    after_sale_id: Mapped[int] = mapped_column(ForeignKey("after_sales.id", ondelete="CASCADE"), nullable=False, index=True)
    type: Mapped[AfterSaleEvidenceType] = mapped_column(Enum(AfterSaleEvidenceType), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    ocr_result: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    after_sale: Mapped[AfterSale] = relationship(back_populates="evidences")


class RefundRecord(TimestampMixin, Base):
    __tablename__ = "refund_records"
    __table_args__ = (
        Index("idx_refund_records_after_sale_id_created_at", "after_sale_id", "created_at"),
        Index("idx_refund_records_order_id_status", "order_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    after_sale_id: Mapped[int] = mapped_column(ForeignKey("after_sales.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"))
    channel: Mapped[PaymentChannel] = mapped_column(Enum(PaymentChannel), nullable=False)
    refund_no: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[RefundRecordStatus] = mapped_column(
        Enum(RefundRecordStatus), default=RefundRecordStatus.pending, server_default=RefundRecordStatus.pending.value, nullable=False
    )
    finance_payload: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    remark: Mapped[str | None] = mapped_column(Text)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    max_retry_count: Mapped[int] = mapped_column(Integer, default=3, server_default="3", nullable=False)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    after_sale: Mapped[AfterSale] = relationship(back_populates="refund_records")
    order: Mapped[Order] = relationship()
    payment: Mapped["Payment | None"] = relationship()


class ProductReview(TimestampMixin, Base):
    __tablename__ = "product_reviews"
    __table_args__ = (
        Index("idx_product_reviews_product_status_created_at", "product_id", "status", "created_at"),
        Index("idx_product_reviews_customer_created_at", "customer_id", "created_at"),
        Index("idx_product_reviews_product_id", "product_id"),
        Index("idx_product_reviews_order_id", "order_id"),
        Index("idx_product_reviews_like_count_created_at", "like_count", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    images: Mapped[list[str] | None] = mapped_column(json_type)
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    status: Mapped[ReviewStatus] = mapped_column(Enum(ReviewStatus), default=ReviewStatus.published, nullable=False)
    like_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    product: Mapped[Product] = relationship(back_populates="reviews")
    order: Mapped[Order] = relationship()
    order_item: Mapped[OrderItem] = relationship(back_populates="reviews")
    customer: Mapped[Customer] = relationship(back_populates="product_reviews")
    likes: Mapped[list["ProductReviewLike"]] = relationship(back_populates="review", cascade="all, delete-orphan")


class ProductReviewLike(Base):
    __tablename__ = "product_review_likes"
    __table_args__ = (
        Index("idx_product_review_likes_review_created_at", "review_id", "created_at"),
        Index("idx_product_review_likes_customer_review", "customer_id", "review_id", unique=True),
        Index("idx_product_review_likes_customer_created_at", "customer_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    review_id: Mapped[int] = mapped_column(ForeignKey("product_reviews.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    review: Mapped[ProductReview] = relationship(back_populates="likes")
    customer: Mapped[Customer] = relationship(back_populates="review_likes")


class FeedbackEntry(TimestampMixin, Base):
    __tablename__ = "feedback_entries"
    __table_args__ = (
        Index("idx_feedback_entries_customer_created_at", "customer_id", "created_at"),
        Index("idx_feedback_entries_status_created_at", "status", "created_at"),
        Index("idx_feedback_entries_type_created_at", "type", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    type: Mapped[FeedbackType] = mapped_column(Enum(FeedbackType), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    images: Mapped[list[str] | None] = mapped_column(json_type)
    contact: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[FeedbackStatus] = mapped_column(Enum(FeedbackStatus), default=FeedbackStatus.submitted, nullable=False)
    customer: Mapped[Customer] = relationship(back_populates="feedback_entries")


class Payment(TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        Index("idx_payments_order_status_id", "order_id", "status", "id"),
        Index("idx_payments_status_created_at", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    channel: Mapped[PaymentChannel] = mapped_column(Enum(PaymentChannel), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    transaction_id: Mapped[str | None] = mapped_column(String(128), index=True)
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus), default=PaymentStatus.pending, nullable=False
    )
    callback_payload: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    order: Mapped[Order] = relationship(back_populates="payments")


class PaymentProviderConfig(TimestampMixin, Base):
    __tablename__ = "payment_provider_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    channel: Mapped[PaymentChannel] = mapped_column(Enum(PaymentChannel), nullable=False, index=True)
    merchant_name: Mapped[str] = mapped_column(String(255), nullable=False)
    merchant_id: Mapped[str] = mapped_column(String(128), nullable=False)
    app_id: Mapped[str | None] = mapped_column(String(128))
    api_key: Mapped[str | None] = mapped_column(String(255))
    private_key: Mapped[str | None] = mapped_column(Text)
    public_key: Mapped[str | None] = mapped_column(Text)
    callback_url: Mapped[str | None] = mapped_column(String(500))
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extra_config: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class LogisticsApiConfig(TimestampMixin, Base):
    __tablename__ = "logistics_api_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    merchant_id: Mapped[str | None] = mapped_column(String(128))
    api_key: Mapped[str | None] = mapped_column(String(255))
    api_secret: Mapped[str | None] = mapped_column(Text)
    callback_url: Mapped[str | None] = mapped_column(String(500))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    extra_config: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class LogisticsCompany(TimestampMixin, Base):
    __tablename__ = "logistics_companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(30))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    orders: Mapped[list[Order]] = relationship(back_populates="logistics_company")


class ShipAddress(TimestampMixin, Base):
    __tablename__ = "ship_addresses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contact: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    province_code: Mapped[str | None] = mapped_column(String(20), index=True)
    city_code: Mapped[str | None] = mapped_column(String(20))
    district_code: Mapped[str | None] = mapped_column(String(20), index=True)
    province: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(50), nullable=False)
    district: Mapped[str] = mapped_column(String(50), nullable=False)
    detail: Mapped[str] = mapped_column(String(255), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    orders: Mapped[list[Order]] = relationship(back_populates="ship_address")


class UserAddress(TimestampMixin, Base):
    __tablename__ = "user_addresses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    contact: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    province_code: Mapped[str | None] = mapped_column(String(20), index=True)
    city_code: Mapped[str | None] = mapped_column(String(20))
    district_code: Mapped[str | None] = mapped_column(String(20), index=True)
    province: Mapped[str] = mapped_column(String(50), nullable=False)
    city: Mapped[str] = mapped_column(String(50), nullable=False)
    district: Mapped[str] = mapped_column(String(50), nullable=False)
    detail: Mapped[str] = mapped_column(String(255), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    customer: Mapped[Customer] = relationship(back_populates="addresses")
    orders: Mapped[list[Order]] = relationship(back_populates="user_address")


class FreightTemplate(TimestampMixin, Base):
    __tablename__ = "freight_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    billing_type: Mapped[FreightBillingType] = mapped_column(
        Enum(FreightBillingType), default=FreightBillingType.by_piece, nullable=False
    )
    rules: Mapped[list[dict[str, Any]]] = mapped_column(json_type, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class Page(TimestampMixin, Base):
    __tablename__ = "pages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    terminal_type: Mapped[str] = mapped_column(String(50), default="web", nullable=False)
    status: Mapped[PageStatus] = mapped_column(Enum(PageStatus), default=PageStatus.draft, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    page_schema: Mapped[dict[str, Any]] = mapped_column(json_type, nullable=False)
    navigation: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    published_slug: Mapped[str | None] = mapped_column(String(255), unique=True)
    published_navigation: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    published_schema: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    creator: Mapped[User | None] = relationship(back_populates="pages")
    templates: Mapped[list["PageTemplate"]] = relationship(back_populates="source_page")


class FormSubmission(Base):
    __tablename__ = "form_submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    page_id: Mapped[int | None] = mapped_column(ForeignKey("pages.id", ondelete="SET NULL"), index=True)
    page_slug: Mapped[str | None] = mapped_column(String(255), index=True)
    form_id: Mapped[str | None] = mapped_column(String(100), index=True)
    form_title: Mapped[str | None] = mapped_column(String(255))
    data: Mapped[dict[str, Any]] = mapped_column(json_type, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    page: Mapped[Page | None] = relationship()


class PageTemplate(TimestampMixin, Base):
    __tablename__ = "page_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(String(100))
    variant: Mapped[str | None] = mapped_column(String(100))
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    source_page_id: Mapped[int | None] = mapped_column(ForeignKey("pages.id", ondelete="SET NULL"))
    template_schema: Mapped[dict[str, Any]] = mapped_column(json_type, nullable=False)
    template_navigation: Mapped[dict[str, Any] | None] = mapped_column(json_type)
    preview_image: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    source_page: Mapped[Page | None] = relationship(back_populates="templates")
    creator: Mapped[User | None] = relationship(back_populates="page_templates")
