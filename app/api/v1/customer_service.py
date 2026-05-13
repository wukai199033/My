from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import inspect, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.api.deps import get_current_active_user, get_db, require_permission
from app.api.v1.cart import resolve_customer_for_user
from app.core.cache import delete_keys, get_json, set_json
from app.core.config import settings
from app.db.base import Base
from app.db.session import SessionLocal
from app.models.entities import (
    Customer,
    CustomerServiceConversation,
    CustomerServiceConversationStatus,
    CustomerServiceMessage,
    CustomerServiceMessageType,
    CustomerServiceSenderType,
    CustomerServiceSetting,
    User,
)
from app.schemas.customer_service import (
    CustomerServiceAssignRequest,
    CustomerServiceConversationCreate,
    CustomerServiceConversationResponse,
    CustomerServiceMessageCreate,
    CustomerServiceMessageResponse,
    CustomerServiceAvailabilityResponse,
    CustomerServiceUnreadSummaryResponse,
    CustomerServiceStaffProfileResponse,
    CustomerServiceStaffProfileUpdate,
    CustomerServiceSettingsResponse,
    CustomerServiceSettingsUpdate,
    CustomerServiceWebSocketMessage,
)
from app.schemas.pagination import PaginatedResponse
from app.services.customer_service import (
    customer_service_manager,
    publish_customer_service_event,
)
from app.services.customer_service_profile_sync import (
    broadcast_customer_profile_update,
    broadcast_staff_profile_update,
)
from app.services.object_storage import build_public_url, put_binary_object
from app.utils.pagination import apply_sorting, paginate_query

router = APIRouter(prefix="/cs", tags=["customer-service"])
ws_router = APIRouter(tags=["customer-service-websocket"])
optional_bearer = HTTPBearer(auto_error=False)
STAFF_PRESENCE_TTL_SECONDS = 45
CS_SENSITIVE_WORDS = ("admin", "客服", "官方", "test")
CS_ALLOWED_AVATAR_TYPES = {"image/jpeg": ".jpg", "image/png": ".png"}
CS_MAX_AVATAR_SIZE = 2 * 1024 * 1024
CS_UNREAD_SUMMARY_CACHE_KEY = "cs:unread-summary"
CS_UNREAD_SUMMARY_CACHE_TTL_SECONDS = 30


def ensure_customer_service_schema(db: Session) -> None:
    bind = db.get_bind()
    inspector = inspect(bind)
    required_tables = {"cs_conversations", "cs_messages", "cs_settings"}
    existing_tables = set(inspector.get_table_names())
    if required_tables.issubset(existing_tables):
        return
    Base.metadata.create_all(
        bind=bind,
        tables=[
            CustomerServiceConversation.__table__,
            CustomerServiceMessage.__table__,
            CustomerServiceSetting.__table__,
        ],
        checkfirst=True,
    )


def has_permission(user: User | None, permission_code: str) -> bool:
    if user is None:
        return False
    if user.is_superuser:
        return True
    return any(permission.code == permission_code for role in user.roles for permission in role.permissions)


def decode_user_from_token(token: str, db: Session) -> User:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        user_id = int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid customer service token") from None

    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Customer service user not found")
    return user


def get_optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(optional_bearer),
    db: Session = Depends(get_db),
) -> User | None:
    if credentials is None:
        return None
    return decode_user_from_token(credentials.credentials, db)


def get_or_create_settings(db: Session) -> CustomerServiceSetting:
    ensure_customer_service_schema(db)
    setting = db.scalar(select(CustomerServiceSetting).limit(1))
    if setting is not None:
        return setting
    setting = CustomerServiceSetting()
    db.add(setting)
    db.commit()
    db.refresh(setting)
    return setting


def build_message_dedupe_key(conversation_id: int, client_message_id: str) -> str:
    return f"cs:message:{conversation_id}:{client_message_id}"


def get_cached_message(
    db: Session,
    *,
    conversation_id: int,
    client_message_id: str | None,
) -> CustomerServiceMessage | None:
    if not client_message_id:
        return None
    cached = get_json(build_message_dedupe_key(conversation_id, client_message_id))
    message_id = int(cached.get("message_id") or 0) if cached else 0
    if message_id <= 0:
        return None
    return db.scalar(select(CustomerServiceMessage).where(CustomerServiceMessage.id == message_id))


def cache_message_reference(conversation_id: int, client_message_id: str | None, message: CustomerServiceMessage) -> None:
    if not client_message_id:
        return
    set_json(
        build_message_dedupe_key(conversation_id, client_message_id),
        {"message_id": message.id},
        ttl_seconds=86400,
    )


def invalidate_unread_summary_cache() -> None:
    delete_keys(CS_UNREAD_SUMMARY_CACHE_KEY)


def get_unread_summary(db: Session) -> CustomerServiceUnreadSummaryResponse:
    cached = get_json(CS_UNREAD_SUMMARY_CACHE_KEY)
    if cached and cached.get("updated_at"):
        return CustomerServiceUnreadSummaryResponse.model_validate(cached)

    conversations = db.execute(select(CustomerServiceConversation.id, CustomerServiceConversation.unread_count)).all()
    by_conversation = {
        str(conversation_id): unread_count
        for conversation_id, unread_count in conversations
        if int(unread_count or 0) > 0
    }
    payload = CustomerServiceUnreadSummaryResponse(
        total_unread=sum(by_conversation.values()),
        unread_conversation_count=len(by_conversation),
        by_conversation=by_conversation,
        updated_at=datetime.now(timezone.utc),
    )
    set_json(
        CS_UNREAD_SUMMARY_CACHE_KEY,
        payload.model_dump(mode="json"),
        ttl_seconds=CS_UNREAD_SUMMARY_CACHE_TTL_SECONDS,
    )
    return payload


def list_conversation_messages(
    db: Session,
    *,
    conversation_id: int,
    after_id: int | None = None,
) -> list[CustomerServiceMessage]:
    stmt = (
        select(CustomerServiceMessage)
        .where(CustomerServiceMessage.conversation_id == conversation_id)
        .order_by(CustomerServiceMessage.created_at.asc(), CustomerServiceMessage.id.asc())
    )
    if after_id:
        stmt = stmt.where(CustomerServiceMessage.id > after_id)
    return list(db.scalars(stmt))


def get_staff_profile_map(db: Session, user_ids: set[int]) -> dict[int, dict[str, str | None]]:
    resolved_ids = {user_id for user_id in user_ids if user_id > 0}
    if not resolved_ids:
        return {}

    users = list(db.scalars(select(User).where(User.id.in_(resolved_ids))))
    if not users:
        return {}

    emails = {user.email for user in users if user.email}
    phones = {user.phone for user in users if user.phone}
    customer_by_email: dict[str, Customer] = {}
    customer_by_phone: dict[str, Customer] = {}
    if emails or phones:
        conditions = []
        if emails:
            conditions.append(Customer.email.in_(emails))
        if phones:
            conditions.append(Customer.phone.in_(phones))
        for customer in db.scalars(select(Customer).where(or_(*conditions)).order_by(Customer.id.desc())):
            if customer.email and customer.email not in customer_by_email:
                customer_by_email[customer.email] = customer
            if customer.phone and customer.phone not in customer_by_phone:
                customer_by_phone[customer.phone] = customer

    profiles: dict[int, dict[str, str | None]] = {}
    for user in users:
        matched_customer = (
            customer_by_email.get(user.email) if user.email else None
        ) or (customer_by_phone.get(user.phone) if user.phone else None)
        profiles[user.id] = {
            "name": user.username,
            "avatar_url": matched_customer.avatar_url if matched_customer else None,
        }
    return profiles


def get_staff_profile(
    db: Session,
    *,
    user_id: int | None,
    staff_profiles: dict[int, dict[str, str | None]] | None = None,
) -> dict[str, str | None] | None:
    if not user_id:
        return None
    if staff_profiles and user_id in staff_profiles:
        return staff_profiles[user_id]
    profiles = get_staff_profile_map(db, {user_id})
    return profiles.get(user_id)


def build_message_event_payload(
    db: Session,
    *,
    conversation: CustomerServiceConversation,
    message: CustomerServiceMessage,
    client_message_id: str | None = None,
) -> dict:
    payload: dict = {
        "type": "message",
        "conversation": serialize_conversation(conversation, db=db).model_dump(mode="json"),
        "message": serialize_message(message, conversation=conversation, db=db).model_dump(mode="json"),
    }
    if client_message_id:
        payload["client_message_id"] = client_message_id
    return payload


def serialize_availability(setting: CustomerServiceSetting) -> CustomerServiceAvailabilityResponse:
    active_staff_count = customer_service_manager.get_online_staff_count(STAFF_PRESENCE_TTL_SECONDS)
    offline_message = (setting.offline_message or "").strip()
    return CustomerServiceAvailabilityResponse(
        online=active_staff_count > 0,
        active_staff_count=active_staff_count,
        working_hours=setting.working_hours,
        message="客服在线，可实时回复。" if active_staff_count > 0 else (offline_message or "当前客服暂时不在线，可先留言，我们会尽快回复。"),
    )


def serialize_staff_profile(db: Session, current_user: User) -> CustomerServiceStaffProfileResponse:
    customer = resolve_customer_for_user(db, current_user)
    return CustomerServiceStaffProfileResponse(
        user_id=current_user.id,
        username=current_user.username,
        avatar_url=customer.avatar_url,
    )


def serialize_conversation(
    conversation: CustomerServiceConversation,
    *,
    db: Session,
    staff_profiles: dict[int, dict[str, str | None]] | None = None,
) -> CustomerServiceConversationResponse:
    last_message = conversation.messages[-1] if conversation.messages else None
    assigned_profile = get_staff_profile(
        db,
        user_id=conversation.assigned_to,
        staff_profiles=staff_profiles,
    )
    return CustomerServiceConversationResponse(
        id=conversation.id,
        customer_id=conversation.customer_id,
        visitor_identifier=conversation.visitor_identifier,
        customer_name=conversation.customer.name if conversation.customer else conversation.visitor_identifier,
        customer_avatar_url=conversation.customer.avatar_url if conversation.customer else None,
        status=conversation.status.value if hasattr(conversation.status, "value") else str(conversation.status),
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        last_message_at=conversation.last_message_at,
        unread_count=conversation.unread_count,
        assigned_to=conversation.assigned_to,
        assigned_to_name=(assigned_profile or {}).get("name"),
        assigned_to_avatar_url=(assigned_profile or {}).get("avatar_url"),
        last_message_preview=last_message.content[:80] if last_message else None,
    )


def serialize_message(
    message: CustomerServiceMessage,
    *,
    conversation: CustomerServiceConversation,
    db: Session,
    staff_profiles: dict[int, dict[str, str | None]] | None = None,
) -> CustomerServiceMessageResponse:
    sender_name = "客服"
    sender_avatar_url: str | None = None
    if message.sender_type == CustomerServiceSenderType.customer:
        sender_name = conversation.customer.name if conversation.customer else conversation.visitor_identifier
        sender_avatar_url = conversation.customer.avatar_url if conversation.customer else None
    elif message.sender_id:
        sender_profile = get_staff_profile(
            db,
            user_id=message.sender_id,
            staff_profiles=staff_profiles,
        ) or {}
        sender_name = sender_profile.get("name") or sender_name
        sender_avatar_url = sender_profile.get("avatar_url")
    return CustomerServiceMessageResponse(
        id=message.id,
        conversation_id=message.conversation_id,
        sender_type=message.sender_type.value if hasattr(message.sender_type, "value") else str(message.sender_type),
        sender_id=message.sender_id,
        sender_name=sender_name,
        sender_avatar_url=sender_avatar_url,
        content=message.content,
        message_type=message.message_type.value if hasattr(message.message_type, "value") else str(message.message_type),
        created_at=message.created_at,
        is_read=message.is_read,
    )


def require_staff_access(user: User | None, permission_code: str) -> User:
    if not has_permission(user, permission_code):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Missing customer service staff permission")
    return user  # type: ignore[return-value]


def get_conversation_or_404(db: Session, conversation_id: int) -> CustomerServiceConversation:
    ensure_customer_service_schema(db)
    conversation = db.scalar(
        select(CustomerServiceConversation)
        .options(
            selectinload(CustomerServiceConversation.messages),
            joinedload(CustomerServiceConversation.assigned_user),
            joinedload(CustomerServiceConversation.customer),
        )
        .where(CustomerServiceConversation.id == conversation_id)
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


def mark_messages_as_read(
    db: Session,
    conversation: CustomerServiceConversation,
    *,
    receiver_type: CustomerServiceSenderType,
) -> None:
    changed = False
    should_reset_unread = receiver_type == CustomerServiceSenderType.staff and conversation.unread_count > 0
    for message in conversation.messages:
        if message.sender_type != receiver_type and not message.is_read:
            message.is_read = True
            changed = True
    if receiver_type == CustomerServiceSenderType.staff:
        conversation.unread_count = 0
    if changed or should_reset_unread:
        db.commit()
        db.refresh(conversation)
        invalidate_unread_summary_cache()


def create_message_record(
    db: Session,
    conversation: CustomerServiceConversation,
    *,
    sender_type: CustomerServiceSenderType,
    sender_id: int | None,
    content: str,
    message_type: CustomerServiceMessageType,
) -> CustomerServiceMessage:
    if conversation.status == CustomerServiceConversationStatus.closed:
        raise HTTPException(status_code=409, detail="Conversation already closed")

    now = datetime.now(timezone.utc)
    message = CustomerServiceMessage(
        conversation_id=conversation.id,
        sender_type=sender_type,
        sender_id=sender_id,
        content=content.strip(),
        message_type=message_type,
        is_read=False,
    )
    db.add(message)
    conversation.last_message_at = now
    if sender_type == CustomerServiceSenderType.customer:
        if customer_service_manager.has_staff_connection(conversation.id):
            message.is_read = True
            conversation.unread_count = 0
        else:
            conversation.unread_count += 1
    db.commit()
    db.refresh(message)
    db.refresh(conversation)
    invalidate_unread_summary_cache()
    return message


def create_or_get_message_record(
    db: Session,
    conversation: CustomerServiceConversation,
    *,
    sender_type: CustomerServiceSenderType,
    sender_id: int | None,
    content: str,
    message_type: CustomerServiceMessageType,
    client_message_id: str | None = None,
) -> CustomerServiceMessage:
    cached_message = get_cached_message(
        db,
        conversation_id=conversation.id,
        client_message_id=client_message_id,
    )
    if cached_message is not None:
        return cached_message
    message = create_message_record(
        db,
        conversation,
        sender_type=sender_type,
        sender_id=sender_id,
        content=content,
        message_type=message_type,
    )
    cache_message_reference(conversation.id, client_message_id, message)
    return message


@router.get("/conversations", response_model=PaginatedResponse[CustomerServiceConversationResponse], summary="List customer service conversations")
def list_conversations(
    keyword: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    assigned_to: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="last_message_at"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    _: User = Depends(require_permission("customer_service:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CustomerServiceConversationResponse]:
    ensure_customer_service_schema(db)
    stmt = (
        select(CustomerServiceConversation)
        .options(
            selectinload(CustomerServiceConversation.messages),
            joinedload(CustomerServiceConversation.assigned_user),
            joinedload(CustomerServiceConversation.customer),
        )
        .outerjoin(Customer, Customer.id == CustomerServiceConversation.customer_id)
    )
    if keyword:
        stmt = stmt.where(
            or_(
                CustomerServiceConversation.visitor_identifier.ilike(f"%{keyword}%"),
                Customer.name.ilike(f"%{keyword}%"),
                Customer.phone.ilike(f"%{keyword}%"),
            )
        )
    if status_filter:
        stmt = stmt.where(CustomerServiceConversation.status == status_filter)
    if assigned_to is not None:
        stmt = stmt.where(CustomerServiceConversation.assigned_to == assigned_to)
    stmt = apply_sorting(
        stmt,
        CustomerServiceConversation,
        sort_by,
        sort_order,
        {"id", "created_at", "updated_at", "last_message_at", "status", "unread_count"},
    )
    total, items = paginate_query(stmt, db, page, page_size)
    staff_profiles = get_staff_profile_map(db, {item.assigned_to for item in items if item.assigned_to})
    return PaginatedResponse(
        items=[serialize_conversation(item, db=db, staff_profiles=staff_profiles) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/unread-summary", response_model=CustomerServiceUnreadSummaryResponse, summary="Get customer service unread summary")
def get_customer_service_unread_summary(
    _: User = Depends(require_permission("customer_service:read")),
    db: Session = Depends(get_db),
) -> CustomerServiceUnreadSummaryResponse:
    ensure_customer_service_schema(db)
    return get_unread_summary(db)


@router.post("/conversations", response_model=CustomerServiceConversationResponse, summary="Create or reuse customer service conversation")
def create_conversation(
    payload: CustomerServiceConversationCreate,
    db: Session = Depends(get_db),
) -> CustomerServiceConversationResponse:
    ensure_customer_service_schema(db)
    visitor_identifier = payload.visitor_identifier or f"visitor_{uuid4().hex}"
    if payload.customer_id is not None:
        existing_by_customer = db.scalar(
            select(CustomerServiceConversation)
            .options(
                selectinload(CustomerServiceConversation.messages),
                joinedload(CustomerServiceConversation.assigned_user),
                joinedload(CustomerServiceConversation.customer),
            )
            .where(
                CustomerServiceConversation.customer_id == payload.customer_id,
                CustomerServiceConversation.status == CustomerServiceConversationStatus.active,
            )
            .order_by(CustomerServiceConversation.id.desc())
            .limit(1)
        )
        if existing_by_customer is not None:
            return serialize_conversation(existing_by_customer, db=db)
    existing = db.scalar(
        select(CustomerServiceConversation)
        .options(
            selectinload(CustomerServiceConversation.messages),
            joinedload(CustomerServiceConversation.assigned_user),
            joinedload(CustomerServiceConversation.customer),
        )
        .where(
            CustomerServiceConversation.visitor_identifier == visitor_identifier,
            CustomerServiceConversation.status == CustomerServiceConversationStatus.active,
        )
        .order_by(CustomerServiceConversation.id.desc())
        .limit(1)
    )
    if existing is not None:
        return serialize_conversation(existing, db=db)

    conversation = CustomerServiceConversation(
        customer_id=payload.customer_id,
        visitor_identifier=visitor_identifier,
        status=CustomerServiceConversationStatus.active,
        unread_count=0,
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    setting = get_or_create_settings(db)
    welcome_message = setting.welcome_message.strip()
    if welcome_message:
        create_message_record(
            db,
            conversation,
            sender_type=CustomerServiceSenderType.staff,
            sender_id=None,
            content=welcome_message,
            message_type=CustomerServiceMessageType.text,
        )

    conversation = get_conversation_or_404(db, conversation.id)
    return serialize_conversation(conversation, db=db)


@router.get("/conversations/{conversation_id}/messages", response_model=list[CustomerServiceMessageResponse], summary="List conversation messages")
def list_messages(
    conversation_id: int,
    visitor_identifier: str | None = Query(default=None),
    after_id: int | None = Query(default=None, ge=0),
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> list[CustomerServiceMessageResponse]:
    ensure_customer_service_schema(db)
    conversation = get_conversation_or_404(db, conversation_id)

    if visitor_identifier and conversation.visitor_identifier == visitor_identifier:
        mark_messages_as_read(db, conversation, receiver_type=CustomerServiceSenderType.customer)
    else:
        require_staff_access(current_user, "customer_service:read")
        mark_messages_as_read(db, conversation, receiver_type=CustomerServiceSenderType.staff)

    messages = list_conversation_messages(db, conversation_id=conversation_id, after_id=after_id)
    staff_profiles = get_staff_profile_map(
        db,
        {message.sender_id for message in messages if message.sender_type == CustomerServiceSenderType.staff and message.sender_id},
    )
    return [
        serialize_message(message, conversation=conversation, db=db, staff_profiles=staff_profiles)
        for message in messages
    ]


@router.post("/conversations/{conversation_id}/messages", response_model=CustomerServiceMessageResponse, summary="Create conversation message")
def create_message(
    conversation_id: int,
    payload: CustomerServiceMessageCreate,
    visitor_identifier: str | None = Query(default=None),
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> CustomerServiceMessageResponse:
    ensure_customer_service_schema(db)
    conversation = get_conversation_or_404(db, conversation_id)

    if visitor_identifier and conversation.visitor_identifier == visitor_identifier:
        sender_type = CustomerServiceSenderType.customer
        sender_id = None
    else:
        staff_user = require_staff_access(current_user, "customer_service:update")
        customer_service_manager.touch_staff_presence(staff_user.id)
        sender_type = CustomerServiceSenderType.staff
        sender_id = staff_user.id

    message = create_or_get_message_record(
        db,
        conversation,
        sender_type=sender_type,
        sender_id=sender_id,
        content=payload.content,
        message_type=CustomerServiceMessageType(payload.message_type),
        client_message_id=payload.client_message_id,
    )
    publish_customer_service_event(
        conversation_id,
        build_message_event_payload(
            db,
            conversation=get_conversation_or_404(db, conversation_id),
            message=message,
            client_message_id=payload.client_message_id,
        ),
    )
    return serialize_message(message, conversation=get_conversation_or_404(db, conversation_id), db=db)


@router.put("/conversations/{conversation_id}/assign", response_model=CustomerServiceConversationResponse, summary="Assign conversation")
def assign_conversation(
    conversation_id: int,
    payload: CustomerServiceAssignRequest,
    _: User = Depends(require_permission("customer_service:update")),
    db: Session = Depends(get_db),
) -> CustomerServiceConversationResponse:
    ensure_customer_service_schema(db)
    conversation = get_conversation_or_404(db, conversation_id)
    if payload.assigned_to is not None:
        assignee = db.get(User, payload.assigned_to)
        if assignee is None:
            raise HTTPException(status_code=404, detail="Assignee not found")
        conversation.assigned_to = assignee.id
    else:
        conversation.assigned_to = None
    db.commit()
    db.refresh(conversation)
    conversation = get_conversation_or_404(db, conversation_id)
    return serialize_conversation(conversation, db=db)


@router.put("/conversations/{conversation_id}/close", response_model=CustomerServiceConversationResponse, summary="Close conversation")
def close_conversation(
    conversation_id: int,
    _: User = Depends(require_permission("customer_service:update")),
    db: Session = Depends(get_db),
) -> CustomerServiceConversationResponse:
    ensure_customer_service_schema(db)
    conversation = get_conversation_or_404(db, conversation_id)
    conversation.status = CustomerServiceConversationStatus.closed
    db.commit()
    db.refresh(conversation)
    conversation = get_conversation_or_404(db, conversation_id)
    return serialize_conversation(conversation, db=db)


@router.get("/availability", response_model=CustomerServiceAvailabilityResponse, summary="Get customer service availability")
def get_customer_service_availability(
    db: Session = Depends(get_db),
) -> CustomerServiceAvailabilityResponse:
    ensure_customer_service_schema(db)
    return serialize_availability(get_or_create_settings(db))


@router.post("/staff/presence", response_model=CustomerServiceAvailabilityResponse, summary="Report customer service staff presence")
def report_customer_service_staff_presence(
    current_user: User = Depends(require_permission("customer_service:update")),
    db: Session = Depends(get_db),
) -> CustomerServiceAvailabilityResponse:
    ensure_customer_service_schema(db)
    customer_service_manager.touch_staff_presence(current_user.id)
    return serialize_availability(get_or_create_settings(db))


@router.get("/settings", response_model=CustomerServiceSettingsResponse, summary="Get customer service settings")
def get_settings_endpoint(
    db: Session = Depends(get_db),
) -> CustomerServiceSettingsResponse:
    ensure_customer_service_schema(db)
    return CustomerServiceSettingsResponse.model_validate(get_or_create_settings(db))


@router.put("/settings", response_model=CustomerServiceSettingsResponse, summary="Update customer service settings")
def update_settings(
    payload: CustomerServiceSettingsUpdate,
    current_user: User = Depends(require_permission("customer_service:update")),
    db: Session = Depends(get_db),
) -> CustomerServiceSettingsResponse:
    ensure_customer_service_schema(db)
    setting = get_or_create_settings(db)
    setting.working_hours = payload.working_hours
    setting.welcome_message = payload.welcome_message
    setting.offline_message = payload.offline_message
    setting.updated_by = current_user.id
    db.commit()
    db.refresh(setting)
    return CustomerServiceSettingsResponse.model_validate(setting)


@router.get("/settings/profile", response_model=CustomerServiceStaffProfileResponse, summary="Get current customer service staff profile")
def get_staff_profile_settings(
    current_user: User = Depends(require_permission("customer_service:read")),
    db: Session = Depends(get_db),
) -> CustomerServiceStaffProfileResponse:
    ensure_customer_service_schema(db)
    return serialize_staff_profile(db, current_user)


@router.patch("/settings/profile", response_model=CustomerServiceStaffProfileResponse, summary="Update current customer service staff profile")
def update_staff_profile_settings(
    payload: CustomerServiceStaffProfileUpdate,
    current_user: User = Depends(require_permission("customer_service:update")),
    db: Session = Depends(get_db),
) -> CustomerServiceStaffProfileResponse:
    ensure_customer_service_schema(db)
    username = payload.username.strip()
    if any(word in username for word in CS_SENSITIVE_WORDS):
        raise HTTPException(status_code=400, detail="Nickname contains blocked words")

    current_user.username = username
    customer = resolve_customer_for_user(db, current_user)
    customer.name = username
    db.commit()
    db.refresh(current_user)
    db.refresh(customer)
    broadcast_staff_profile_update(db, staff_id=current_user.id, name=current_user.username, avatar_url=customer.avatar_url)
    return CustomerServiceStaffProfileResponse(
        user_id=current_user.id,
        username=current_user.username,
        avatar_url=customer.avatar_url,
    )


@router.post("/settings/profile/avatar", response_model=CustomerServiceStaffProfileResponse, summary="Upload current customer service staff avatar")
async def upload_staff_profile_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission("customer_service:update")),
    db: Session = Depends(get_db),
) -> CustomerServiceStaffProfileResponse:
    ensure_customer_service_schema(db)
    content_type = file.content_type or ""
    if content_type not in CS_ALLOWED_AVATAR_TYPES:
        raise HTTPException(status_code=400, detail="Only JPEG and PNG are supported")
    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(payload) > CS_MAX_AVATAR_SIZE:
        raise HTTPException(status_code=400, detail="Avatar size must be less than or equal to 2 MB")

    suffix = CS_ALLOWED_AVATAR_TYPES[content_type]
    object_key = f"avatars/{uuid4().hex}{suffix}"
    put_binary_object(object_key, payload, content_type)
    avatar_url = build_public_url(object_key)

    customer = resolve_customer_for_user(db, current_user)
    customer.avatar_url = avatar_url
    db.commit()
    db.refresh(customer)
    broadcast_staff_profile_update(db, staff_id=current_user.id, name=current_user.username, avatar_url=customer.avatar_url)
    return CustomerServiceStaffProfileResponse(
        user_id=current_user.id,
        username=current_user.username,
        avatar_url=customer.avatar_url,
    )


@ws_router.websocket("/ws/cs/{conversation_id}")
async def customer_service_ws(
    websocket: WebSocket,
    conversation_id: int,
    visitor: str | None = Query(default=None),
    token: str | None = Query(default=None),
) -> None:
    db = SessionLocal()
    resolved_sender_id: int | None = None
    try:
        ensure_customer_service_schema(db)
        conversation = get_conversation_or_404(db, conversation_id)
        sender_type: CustomerServiceSenderType
        sender_id: int | None

        if visitor and conversation.visitor_identifier == visitor:
            sender_type = CustomerServiceSenderType.customer
            sender_id = None
        elif token:
            user = decode_user_from_token(token, db)
            require_staff_access(user, "customer_service:update")
            sender_type = CustomerServiceSenderType.staff
            sender_id = user.id
            customer_service_manager.touch_staff_presence(user.id)
        else:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Customer service auth required")
            return

        await websocket.accept()
        resolved_sender_id = sender_id
        await customer_service_manager.connect(
            conversation_id,
            websocket,
            sender_type=sender_type.value,
            sender_id=sender_id,
        )
        mark_messages_as_read(db, conversation, receiver_type=sender_type)

        while True:
            payload = CustomerServiceWebSocketMessage.model_validate(await websocket.receive_json())
            if payload.sender_type != sender_type.value:
                await websocket.send_json({"type": "error", "detail": "Sender type mismatch"})
                continue

            if payload.type == "ping":
                if sender_type == CustomerServiceSenderType.staff and sender_id is not None:
                    customer_service_manager.touch_staff_presence(sender_id)
                await websocket.send_json({"type": "pong", "server_time": datetime.now(timezone.utc).isoformat()})
                continue

            if payload.type == "sync":
                await websocket.send_json(
                    {
                        "type": "sync",
                        "messages": [
                            serialize_message(
                                message,
                                conversation=conversation,
                                db=db,
                                staff_profiles=get_staff_profile_map(
                                    db,
                                    {
                                        item.sender_id
                                        for item in list_conversation_messages(
                                            db,
                                            conversation_id=conversation_id,
                                            after_id=payload.last_message_id,
                                        )
                                        if item.sender_type == CustomerServiceSenderType.staff and item.sender_id
                                    },
                                ),
                            ).model_dump(mode="json")
                            for message in list_conversation_messages(
                                db,
                                conversation_id=conversation_id,
                                after_id=payload.last_message_id,
                            )
                        ],
                    }
                )
                continue

            conversation = get_conversation_or_404(db, conversation_id)
            message = create_or_get_message_record(
                db,
                conversation,
                sender_type=sender_type,
                sender_id=sender_id,
                content=payload.content,
                message_type=CustomerServiceMessageType(payload.message_type),
                client_message_id=payload.client_message_id,
            )
            response_payload = build_message_event_payload(
                db,
                conversation=get_conversation_or_404(db, conversation_id),
                message=message,
                client_message_id=payload.client_message_id,
            )
            publish_customer_service_event(conversation_id, response_payload)
    except WebSocketDisconnect:
        pass
    except HTTPException as exc:
        if websocket.client_state.name == "CONNECTED":
            await websocket.send_json({"type": "error", "detail": exc.detail})
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason=str(exc.detail))
    except Exception:
        if websocket.client_state.name == "CONNECTED":
            await websocket.send_json({"type": "error", "detail": "Customer service websocket disconnected unexpectedly"})
            await websocket.close(code=status.WS_1011_INTERNAL_ERROR)
    finally:
        await customer_service_manager.disconnect(
            conversation_id,
            websocket,
            sender_type=sender_type.value if "sender_type" in locals() else None,
            sender_id=resolved_sender_id,
        )
        db.close()
