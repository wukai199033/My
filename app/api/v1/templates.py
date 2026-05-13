from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_permission
from app.db.init_data import seed_demo_storefront
from app.models.entities import Page, PageTemplate, User
from app.schemas.page import PageResponse, TemplateCreateRequest, TemplateInstantiateRequest, TemplateResponse, TemplateUpdateRequest
from app.schemas.pagination import PaginatedResponse
from app.utils.pagination import apply_sorting, paginate_query

router = APIRouter(prefix="/templates", tags=["templates"])


def build_template_response(template: PageTemplate) -> TemplateResponse:
    return TemplateResponse(
        id=template.id,
        name=template.name,
        description=template.description,
        source_page_id=template.source_page_id,
        page_schema=template.template_schema,
        template_schema=template.template_schema,
        template_navigation=template.template_navigation,
        preview_image=template.preview_image,
        category=getattr(template, "category", None),
        variant=getattr(template, "variant", None),
        is_system=bool(getattr(template, "is_system", False)),
        created_by=template.created_by,
        created_at=template.created_at,
        updated_at=template.updated_at,
    )


@router.get("", response_model=PaginatedResponse[TemplateResponse], summary="List page templates")
def list_templates(
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    _: User = Depends(require_permission("page:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TemplateResponse]:
    seed_demo_storefront(db)
    db.commit()
    stmt = select(PageTemplate)
    if keyword:
        stmt = stmt.where(PageTemplate.name.ilike(f"%{keyword}%"))
    stmt = apply_sorting(stmt, PageTemplate, sort_by, sort_order, {"id", "name", "source_page_id"})
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(items=[build_template_response(item) for item in items], total=total, page=page, page_size=page_size)


@router.get("/{template_id}", response_model=TemplateResponse, summary="Get page template detail")
def get_template(
    template_id: int,
    _: User = Depends(require_permission("page:read")),
    db: Session = Depends(get_db),
) -> TemplateResponse:
    template = db.get(PageTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Template not found")
    return build_template_response(template)


@router.post("", response_model=TemplateResponse, summary="Save a page as template")
def save_template(payload: TemplateCreateRequest, current_user: User = Depends(require_permission("page:create")), db: Session = Depends(get_db)) -> TemplateResponse:
    page = db.get(Page, payload.source_page_id) if payload.source_page_id else None
    if payload.source_page_id and page is None:
        raise HTTPException(status_code=404, detail="Source page not found")
    template_schema = payload.page_schema or (page.page_schema if page is not None else None)
    if template_schema is None:
        raise HTTPException(status_code=422, detail="page_schema is required when source_page_id is not provided")
    duplicate = db.scalar(select(PageTemplate).where(PageTemplate.name == payload.name))
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Template name already exists")
    template = PageTemplate(
        name=payload.name,
        description=payload.description,
        source_page_id=page.id if page is not None else None,
        template_schema=template_schema,
        template_navigation=payload.template_navigation if payload.template_navigation is not None else (page.navigation if page is not None else None),
        preview_image=payload.preview_image,
        created_by=current_user.id,
    )
    if hasattr(template, "category"):
        setattr(template, "category", payload.category)
    if hasattr(template, "variant"):
        setattr(template, "variant", payload.variant)
    if hasattr(template, "is_system"):
        setattr(template, "is_system", payload.is_system)
    db.add(template)
    db.commit()
    db.refresh(template)
    return build_template_response(template)


@router.put("/{template_id}", response_model=TemplateResponse, summary="Update a page template")
def update_template(
    template_id: int,
    payload: TemplateUpdateRequest,
    _: User = Depends(require_permission("page:update")),
    db: Session = Depends(get_db),
) -> TemplateResponse:
    template = db.get(PageTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Template not found")
    if payload.name and payload.name != template.name:
        duplicate = db.scalar(select(PageTemplate).where(PageTemplate.name == payload.name, PageTemplate.id != template_id))
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Template name already exists")
        template.name = payload.name
    if payload.description is not None:
        template.description = payload.description
    if payload.preview_image is not None:
        template.preview_image = payload.preview_image
    if payload.page_schema is not None:
        template.template_schema = payload.page_schema
    if payload.template_navigation is not None:
        template.template_navigation = payload.template_navigation
    if payload.category is not None and hasattr(template, "category"):
        setattr(template, "category", payload.category)
    if payload.variant is not None and hasattr(template, "variant"):
        setattr(template, "variant", payload.variant)
    if payload.is_system is not None and hasattr(template, "is_system"):
        setattr(template, "is_system", payload.is_system)
    db.commit()
    db.refresh(template)
    return build_template_response(template)


@router.post("/{template_id}/instantiate", response_model=PageResponse, summary="Create a page from template")
def instantiate_template(
    template_id: int,
    payload: TemplateInstantiateRequest,
    current_user: User = Depends(require_permission("page:create")),
    db: Session = Depends(get_db),
) -> Page:
    template = db.get(PageTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Template not found")
    slug = payload.slug or f"template-{template.id}-{uuid4().hex[:8]}"
    duplicate = db.scalar(select(Page).where(Page.slug == slug))
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Page slug already exists")
    page = Page(
        name=payload.name or f"{template.name} Copy",
        slug=slug,
        terminal_type=payload.terminal_type,
        page_schema=dict(template.template_schema),
        navigation=dict(template.template_navigation) if template.template_navigation else None,
        created_by=current_user.id,
    )
    db.add(page)
    db.commit()
    db.refresh(page)
    return page


@router.delete("/{template_id}", response_model=dict[str, str], summary="Delete a page template")
def delete_template(
    template_id: int,
    _: User = Depends(require_permission("page:update")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    template = db.get(PageTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Template not found")
    db.delete(template)
    db.commit()
    return {"detail": "Template deleted"}
