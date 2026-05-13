from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import CustomerServiceConversation, CustomerServiceMessage
from app.services.customer_service import publish_customer_service_event


def broadcast_customer_profile_update(
    db: Session,
    *,
    customer_id: int,
    name: str,
    avatar_url: str | None,
) -> None:
    conversation_ids = db.scalars(
        select(CustomerServiceConversation.id).where(CustomerServiceConversation.customer_id == customer_id)
    ).all()
    for conversation_id in conversation_ids:
        publish_customer_service_event(
            int(conversation_id),
            {
                "type": "profile_updated",
                "participant_type": "customer",
                "participant_id": customer_id,
                "profile": {
                    "name": name,
                    "avatar_url": avatar_url,
                },
            },
        )


def broadcast_staff_profile_update(
    db: Session,
    *,
    staff_id: int,
    name: str,
    avatar_url: str | None,
) -> None:
    assigned_conversation_ids = db.scalars(
        select(CustomerServiceConversation.id).where(CustomerServiceConversation.assigned_to == staff_id)
    ).all()
    message_conversation_ids = db.scalars(
        select(CustomerServiceMessage.conversation_id).where(CustomerServiceMessage.sender_id == staff_id).distinct()
    ).all()
    for conversation_id in set(int(item) for item in [*assigned_conversation_ids, *message_conversation_ids]):
        publish_customer_service_event(
            conversation_id,
            {
                "type": "profile_updated",
                "participant_type": "staff",
                "participant_id": staff_id,
                "profile": {
                    "name": name,
                    "avatar_url": avatar_url,
                },
            },
        )
