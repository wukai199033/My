from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_permission
from app.models.entities import TagLibrary, User
from app.schemas.pagination import PaginatedResponse
from app.schemas.tag import TagLibraryCreate, TagLibraryResponse, TagLibraryUpdate
from app.utils.pagination import apply_sorting, paginate_query

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("", response_model=PaginatedResponse[TagLibraryResponse], summary="List tags")
def list_tags(
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    _: User = Depends(require_permission("tag:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TagLibraryResponse]:
    stmt = select(TagLibrary)
    if keyword:
        stmt = stmt.where(
            or_(
                TagLibrary.name.ilike(f"%{keyword}%"),
                TagLibrary.description.ilike(f"%{keyword}%"),
            )
        )
    stmt = apply_sorting(stmt, TagLibrary, sort_by, sort_order, {"id", "name", "created_at"})
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=TagLibraryResponse, summary="Create a tag")
def create_tag(
    payload: TagLibraryCreate,
    _: User = Depends(require_permission("tag:create")),
    db: Session = Depends(get_db),
) -> TagLibrary:
    duplicate = db.scalar(select(TagLibrary).where(TagLibrary.name == payload.name))
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Tag name already exists")
    tag = TagLibrary(**payload.model_dump())
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


@router.get("/{tag_id}", response_model=TagLibraryResponse, summary="Get tag detail")
def get_tag(
    tag_id: int,
    _: User = Depends(require_permission("tag:read")),
    db: Session = Depends(get_db),
) -> TagLibrary:
    tag = db.get(TagLibrary, tag_id)
    if tag is None:
        raise HTTPException(status_code=404, detail="Tag not found")
    return tag


@router.patch("/{tag_id}", response_model=TagLibraryResponse, summary="Update a tag")
def update_tag(
    tag_id: int,
    payload: TagLibraryUpdate,
    _: User = Depends(require_permission("tag:update")),
    db: Session = Depends(get_db),
) -> TagLibrary:
    tag = db.get(TagLibrary, tag_id)
    if tag is None:
        raise HTTPException(status_code=404, detail="Tag not found")
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("name"):
        duplicate = db.scalar(select(TagLibrary).where(TagLibrary.name == updates["name"], TagLibrary.id != tag.id))
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Tag name already exists")
    for key, value in updates.items():
        setattr(tag, key, value)
    db.commit()
    db.refresh(tag)
    return tag


@router.delete("/{tag_id}", response_model=dict[str, str], summary="Delete a tag")
def delete_tag(
    tag_id: int,
    _: User = Depends(require_permission("tag:delete")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    tag = db.get(TagLibrary, tag_id)
    if tag is None:
        raise HTTPException(status_code=404, detail="Tag not found")
    db.delete(tag)
    db.commit()
    return {"detail": "Tag deleted"}
