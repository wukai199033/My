from __future__ import annotations

from collections.abc import Mapping, Sequence

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_optional_current_active_user
from app.models.entities import Announcement, Page, PageStatus, User
from app.schemas.announcement import (
    AnnouncementCreate,
    AnnouncementReferencePage,
    AnnouncementReferenceResponse,
    AnnouncementResponse,
    AnnouncementUpdate,
)
from app.schemas.pagination import PaginatedResponse
from app.utils.pagination import apply_sorting, paginate_query

router = APIRouter(prefix="/announcements", tags=["announcements"])


def require_announcement_permission(current_user: User | None, permission_code: str) -> None:
    if current_user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    if current_user.is_superuser:
        return
    permissions = {perm.code for role in current_user.roles for perm in role.permissions}
    if permission_code not in permissions:
        raise HTTPException(status_code=403, detail=f"Missing permission: {permission_code}")


def page_schema_uses_api_scroll_notice(node: object) -> bool:
    if not isinstance(node, Mapping):
        return False
    node_type = node.get("type")
    props = node.get("props")
    if node_type == "ScrollNotice" and isinstance(props, Mapping) and props.get("source") == "api":
        return True
    children = node.get("children", [])
    if not isinstance(children, Sequence) or isinstance(children, (str, bytes)):
        return False
    return any(page_schema_uses_api_scroll_notice(child) for child in children)


def collect_scroll_notice_page_references(db: Session) -> list[dict[str, object]]:
    pages = db.scalars(select(Page).where(Page.status.in_([PageStatus.draft, PageStatus.published]))).all()
    references: list[dict[str, object]] = []
    for page in pages:
        schema_sources = [
            ("page_schema", page.page_schema),
            ("published_schema", page.published_schema),
        ]
        matched_sources = [source for source, schema in schema_sources if schema and page_schema_uses_api_scroll_notice(schema)]
        if matched_sources:
            references.append(
                {
                    "page_id": page.id,
                    "page_name": page.name,
                    "slug": page.slug,
                    "status": page.status.value if isinstance(page.status, PageStatus) else str(page.status),
                    "sources": matched_sources,
                }
            )
    return references


def build_announcement_reference_response(announcement: Announcement, db: Session) -> AnnouncementReferenceResponse:
    references = [AnnouncementReferencePage(**item) for item in collect_scroll_notice_page_references(db)]
    can_delete = not (announcement.enabled and references)
    return AnnouncementReferenceResponse(
        announcement_id=announcement.id,
        enabled=announcement.enabled,
        can_delete=can_delete,
        references=references,
    )


@router.get(
    "",
    response_model=list[AnnouncementResponse] | PaginatedResponse[AnnouncementResponse],
    summary="List announcements or public enabled announcements",
)
def list_announcements(
    enabled: bool | None = Query(default=None),
    page: int | None = Query(default=None, ge=1),
    page_size: int | None = Query(default=None, ge=1, le=100),
    sort_by: str = Query(default="sort_order"),
    sort_order: str = Query(default="asc", pattern="^(asc|desc)$"),
    current_user: User | None = Depends(get_optional_current_active_user),
    db: Session = Depends(get_db),
) -> list[AnnouncementResponse] | PaginatedResponse[AnnouncementResponse]:
    stmt = select(Announcement)
    if enabled is not None:
      stmt = stmt.where(Announcement.enabled == enabled)
    stmt = apply_sorting(stmt, Announcement, sort_by, sort_order, {"id", "sort_order", "enabled", "created_at"})

    # Public storefront calls only need enabled announcements and do not provide pagination.
    if enabled is True and page is None and page_size is None:
        return db.scalars(stmt).all()

    require_announcement_permission(current_user, "announcement:read")
    total, items = paginate_query(stmt, db, page or 1, page_size or 20)
    return PaginatedResponse(items=items, total=total, page=page or 1, page_size=page_size or 20)


@router.post("", response_model=AnnouncementResponse, summary="Create announcement")
def create_announcement(
    payload: AnnouncementCreate,
    current_user: User | None = Depends(get_optional_current_active_user),
    db: Session = Depends(get_db),
) -> Announcement:
    require_announcement_permission(current_user, "announcement:create")
    announcement = Announcement(**payload.model_dump())
    db.add(announcement)
    db.commit()
    db.refresh(announcement)
    return announcement


@router.put("/{announcement_id}", response_model=AnnouncementResponse, summary="Update announcement")
def update_announcement(
    announcement_id: int,
    payload: AnnouncementUpdate,
    current_user: User | None = Depends(get_optional_current_active_user),
    db: Session = Depends(get_db),
) -> Announcement:
    require_announcement_permission(current_user, "announcement:update")
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise HTTPException(status_code=404, detail="Announcement not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(announcement, key, value)
    db.commit()
    db.refresh(announcement)
    return announcement


@router.get("/{announcement_id}/references", response_model=AnnouncementReferenceResponse, summary="Get announcement references")
def get_announcement_references(
    announcement_id: int,
    current_user: User | None = Depends(get_optional_current_active_user),
    db: Session = Depends(get_db),
) -> AnnouncementReferenceResponse:
    require_announcement_permission(current_user, "announcement:read")
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise HTTPException(status_code=404, detail="Announcement not found")
    return build_announcement_reference_response(announcement, db)


@router.delete("/{announcement_id}", response_model=dict[str, str], summary="Delete announcement")
def delete_announcement(
    announcement_id: int,
    current_user: User | None = Depends(get_optional_current_active_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    require_announcement_permission(current_user, "announcement:delete")
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise HTTPException(status_code=404, detail="Announcement not found")
    if announcement.enabled:
        reference_result = build_announcement_reference_response(announcement, db)
        if reference_result.references:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Enabled announcement is referenced by ScrollNotice API components",
                    "references": [item.model_dump() for item in reference_result.references],
                },
            )
    db.delete(announcement)
    db.commit()
    return {"detail": "Announcement deleted"}
