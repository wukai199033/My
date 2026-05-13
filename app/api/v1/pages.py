from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import inspect, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.api.deps import get_db, get_current_active_user, require_permission
from app.core.cache import delete_keys, get_json, set_json
from app.db.base import Base
from app.db.init_data import seed_demo_storefront
from app.models.entities import Page, PagePreviewSetting, PageStatus, PageTemplate, SiteSetting, User
from app.schemas.pagination import PaginatedResponse
from app.schemas.page import (
    PageFromTemplateRequest,
    PageCreate,
    PageNavigationPayload,
    PagePreviewSessionResponse,
    PagePreviewSettingsResponse,
    PagePreviewSettingsUpdate,
    PageResponse,
    SiteSettingsPayload,
    SiteSettingsResponse,
    PageUpdate,
)
from app.utils.pagination import apply_sorting, paginate_query

router = APIRouter(prefix="/pages", tags=["pages"])
admin_router = APIRouter(prefix="/admin/page", tags=["pages"])
settings_router = APIRouter(prefix="/settings/page-preview", tags=["pages"])

PREVIEW_TOKEN_TTL_SECONDS = 1800


def resolve_published_page_version(page: Page) -> int:
    if page.published_at is not None:
        return int(page.published_at.timestamp() * 1000)
    return page.version


def build_published_page_payload(page: Page) -> dict:
    return {
        "id": page.id,
        "slug": page.published_slug or page.slug,
        "terminal_type": page.terminal_type,
        "schema": page.published_schema,
        "navigation": page.published_navigation or page.navigation,
        "version": resolve_published_page_version(page),
        "published_at": page.published_at.isoformat() if page.published_at else None,
    }


def ensure_page_preview_settings_schema(db: Session) -> None:
    bind = db.get_bind()
    inspector = inspect(bind)
    if PagePreviewSetting.__tablename__ in set(inspector.get_table_names()):
        return
    Base.metadata.create_all(bind=bind, tables=[PagePreviewSetting.__table__], checkfirst=True)


def get_or_create_page_preview_settings(db: Session) -> PagePreviewSetting:
    ensure_page_preview_settings_schema(db)
    setting = db.scalar(select(PagePreviewSetting).limit(1))
    if setting is not None:
        return setting
    setting = PagePreviewSetting(preview_token_ttl_seconds=PREVIEW_TOKEN_TTL_SECONDS)
    db.add(setting)
    db.commit()
    db.refresh(setting)
    return setting


def build_default_site_settings() -> dict:
    return {
        "theme": {
            "primaryColor": "#ee0a24",
            "accentColor": "#ff6b6b",
            "pageBackground": "#f5f5f5",
            "cardBackground": "#ffffff",
            "textColor": "#1f2329",
            "mutedTextColor": "#8c8c8c",
        },
        "app_shell": {
            "showHeader": False,
            "headerTitle": "Youzan Lite",
            "headerBackground": "#ffffff",
            "headerTextColor": "#1f2329",
            "showGlobalCustomerService": True,
        },
        "legal_documents": {
            "userAgreement": {
                "title": "用户协议",
                "content": "欢迎使用本平台。用户在注册、登录、浏览、下单及使用平台服务前，应当仔细阅读并遵守用户协议内容。若继续使用，即表示你已理解并同意相关约定。",
            },
            "privacyPolicy": {
                "title": "隐私政策",
                "content": "平台将根据业务需要收集和使用必要的个人信息，用于账号登录、订单履约、售后服务与安全风控，并依法采取措施保护你的信息安全。",
            },
            "platformServiceTerms": {
                "title": "平台服务条款",
                "content": "平台提供商品展示、交易撮合、订单处理、售后服务等能力。用户应合法合规使用平台服务，不得利用平台从事任何违法违规活动。",
            },
        },
        "default_navigation": {
            "tabs": [
                {"label": "首页", "icon": "home", "link": {"type": "page", "value": "/"}},
                {"label": "分类", "icon": "app", "link": {"type": "page", "value": "/category"}},
                {"label": "购物车", "icon": "cart", "link": {"type": "page", "value": "/cart"}},
                {"label": "我的", "icon": "user", "link": {"type": "page", "value": "/user"}},
            ],
            "activeColor": "#ee0a24",
            "inactiveColor": "#8c8c8c",
            "defaultActive": 0,
            "backgroundColor": "#ffffff",
        },
        "route_bindings": [
            {"key": "home", "path": "/pages/index/index", "slug": "home", "title": "首页", "enabled": True},
            {"key": "category", "path": "/pages/category/index", "slug": "category", "title": "分类", "enabled": True},
            {"key": "activity", "path": "/pages/activity/index", "slug": "activity", "title": "活动页", "enabled": True},
            {"key": "product-detail", "path": "/pages/goods/detail", "slug": "product-detail", "title": "商品详情", "enabled": True},
            {"key": "cart", "path": "/pages/cart/index", "slug": "cart", "title": "购物车", "enabled": True},
            {"key": "user", "path": "/pages/user/index", "slug": "user", "title": "我的", "enabled": True},
            {"key": "login", "path": "/pages/login/index", "slug": "login", "title": "登录", "enabled": True},
            {"key": "order-list", "path": "/pages/order/list", "slug": "order-list", "title": "订单列表", "enabled": True},
            {"key": "order-detail", "path": "/pages/order/detail", "slug": "order-detail", "title": "订单详情", "enabled": True},
            {"key": "order-checkout", "path": "/pages/order/checkout", "slug": "order-checkout", "title": "订单结算", "enabled": True},
            {"key": "points-mall", "path": "/pages/points/index", "slug": "points-mall", "title": "积分商城", "enabled": True},
            {"key": "points-detail", "path": "/pages/points/detail", "slug": "points-detail", "title": "积分商品详情", "enabled": True},
            {"key": "points-checkout", "path": "/pages/points/checkout", "slug": "points-checkout", "title": "确认兑换", "enabled": True},
            {"key": "points-records", "path": "/pages/user/points", "slug": "points-records", "title": "积分明细", "enabled": True},
            {"key": "after-sale-list", "path": "/pages/after-sale/list", "slug": "after-sale-list", "title": "售后列表", "enabled": True},
            {"key": "after-sale-detail", "path": "/pages/after-sale/detail", "slug": "after-sale-detail", "title": "售后详情", "enabled": True},
            {"key": "after-sale-apply", "path": "/pages/after-sale/apply", "slug": "after-sale-apply", "title": "申请售后", "enabled": True},
            {"key": "return-shipment", "path": "/pages/after-sale/return-ship", "slug": "return-shipment", "title": "退货寄件", "enabled": True},
            {"key": "coupons", "path": "/pages/user/coupons", "slug": "coupons", "title": "我的优惠券", "enabled": True},
            {"key": "favorites", "path": "/pages/user/favorites", "slug": "favorites", "title": "我的收藏", "enabled": True},
            {"key": "address-book", "path": "/pages/user/address/index", "slug": "address-book", "title": "收货地址", "enabled": True},
            {"key": "address-editor", "path": "/pages/user/address/edit", "slug": "address-editor", "title": "编辑地址", "enabled": True},
            {"key": "review-submit", "path": "/pages/review/submit", "slug": "review-submit", "title": "提交评价", "enabled": True},
            {"key": "profile-editor", "path": "/pages/user/profile", "slug": "profile-editor", "title": "个人资料", "enabled": True},
            {"key": "feedback", "path": "/pages/user/feedback", "slug": "feedback", "title": "意见反馈", "enabled": True},
        ],
    }


def merge_route_bindings(route_bindings: list[dict] | None) -> list[dict]:
    defaults = build_default_site_settings()["route_bindings"]
    merged: list[dict] = []
    seen_keys: set[str] = set()
    seen_paths: set[str] = set()
    for item in (route_bindings or []):
      key = str(item.get("key") or "")
      path = str(item.get("path") or "")
      if key:
          seen_keys.add(key)
      if path:
          seen_paths.add(path)
      merged.append(item)
    for item in defaults:
        key = str(item.get("key") or "")
        path = str(item.get("path") or "")
        if key in seen_keys or path in seen_paths:
            continue
        merged.append(item)
    return merged


def get_or_create_site_settings(db: Session) -> SiteSetting:
    setting = db.scalar(select(SiteSetting).limit(1))
    if setting is not None:
        return setting
    defaults = build_default_site_settings()
    setting = SiteSetting(
        theme_config=defaults["theme"],
        app_shell_config=defaults["app_shell"],
        default_navigation=defaults["default_navigation"],
        route_bindings=defaults["route_bindings"],
        legal_documents=defaults["legal_documents"],
    )
    db.add(setting)
    db.commit()
    db.refresh(setting)
    return setting


def build_site_settings_response(setting: SiteSetting) -> SiteSettingsResponse:
    defaults = build_default_site_settings()
    payload = SiteSettingsPayload.model_validate(
        {
            "theme": setting.theme_config or defaults["theme"],
            "app_shell": setting.app_shell_config or defaults["app_shell"],
            "default_navigation": setting.default_navigation or defaults["default_navigation"],
            "route_bindings": merge_route_bindings(setting.route_bindings),
            "legal_documents": setting.legal_documents or defaults["legal_documents"],
        }
    )
    return SiteSettingsResponse(
        theme=payload.theme,
        app_shell=payload.app_shell,
        default_navigation=payload.default_navigation,
        route_bindings=payload.route_bindings,
        legal_documents=payload.legal_documents,
        updated_at=setting.updated_at,
    )


def normalize_h5_base_url(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip().rstrip("/")
    if not normalized:
        return None
    parts = urlsplit(normalized)
    if not parts.scheme or not parts.netloc:
        raise HTTPException(status_code=422, detail="H5 base url must be a complete http(s) url")
    return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/"), "", ""))


def build_preview_path(preview_token: str) -> str:
    return f"/#/pages/preview/index?previewToken={preview_token}"


def build_preview_url(h5_base_url: str | None, preview_token: str) -> str | None:
    base_url = normalize_h5_base_url(h5_base_url)
    if not base_url:
        return None
    return f"{base_url}{build_preview_path(preview_token)}"


def build_preview_page_payload(page: Page, expires_at: datetime) -> dict:
    return {
        "id": page.id,
        "slug": page.slug,
        "terminal_type": page.terminal_type,
        "schema": page.page_schema,
        "navigation": page.navigation,
        "source": "preview",
        "version": page.version,
        "expires_at": expires_at.isoformat(),
    }


def build_preview_session_payload(page: Page, expires_at: datetime) -> dict:
    return {
        "page_id": page.id,
        "slug": page.slug,
        "expires_at": expires_at.isoformat(),
    }


def page_schema_references_page(node: object, target_page_id: int) -> bool:
    if not isinstance(node, Mapping):
        return False
    node_type = node.get("type")
    props = node.get("props")
    if node_type == "BottomNavigation" and isinstance(props, Mapping) and props.get("source") == "page":
        try:
            return int(props.get("pageId")) == target_page_id
        except (TypeError, ValueError):
            return False
    children = node.get("children", [])
    if not isinstance(children, Sequence) or isinstance(children, (str, bytes)):
        return False
    return any(page_schema_references_page(child, target_page_id) for child in children)


def page_is_referenced(page_id: int, db: Session) -> bool:
    template_reference = db.scalar(select(PageTemplate.id).where(PageTemplate.source_page_id == page_id).limit(1))
    if template_reference is not None:
        return True

    pages = db.scalars(select(Page).where(Page.id != page_id, Page.status.in_([PageStatus.draft, PageStatus.published]))).all()
    for item in pages:
        if page_schema_references_page(item.page_schema, page_id):
            return True
        if item.published_schema and page_schema_references_page(item.published_schema, page_id):
            return True
    return False


def ensure_page_can_be_removed(page: Page, db: Session) -> None:
    if page.status == PageStatus.published or page_is_referenced(page.id, db):
        raise HTTPException(status_code=409, detail="Page is already used and cannot be removed")


@settings_router.get("", response_model=PagePreviewSettingsResponse, summary="Get page preview settings")
def get_page_preview_settings(
    _: User = Depends(require_permission("page:read")),
    db: Session = Depends(get_db),
) -> PagePreviewSettingsResponse:
    setting = get_or_create_page_preview_settings(db)
    return PagePreviewSettingsResponse(
        h5_base_url=setting.h5_base_url,
        preview_token_ttl_seconds=setting.preview_token_ttl_seconds,
    )


@settings_router.put("", response_model=PagePreviewSettingsResponse, summary="Update page preview settings")
def update_page_preview_settings(
    payload: PagePreviewSettingsUpdate,
    current_user: User = Depends(require_permission("page:update")),
    db: Session = Depends(get_db),
) -> PagePreviewSettingsResponse:
    setting = get_or_create_page_preview_settings(db)
    setting.h5_base_url = normalize_h5_base_url(payload.h5_base_url)
    setting.preview_token_ttl_seconds = payload.preview_token_ttl_seconds
    setting.updated_by = current_user.id
    db.commit()
    db.refresh(setting)
    return PagePreviewSettingsResponse(
        h5_base_url=setting.h5_base_url,
        preview_token_ttl_seconds=setting.preview_token_ttl_seconds,
    )


@settings_router.get("/site-editor", response_model=SiteSettingsResponse, summary="Get site editor settings")
def get_site_settings(
    _: User = Depends(require_permission("page:read")),
    db: Session = Depends(get_db),
) -> SiteSettingsResponse:
    return build_site_settings_response(get_or_create_site_settings(db))


@settings_router.put("/site-editor", response_model=SiteSettingsResponse, summary="Update site editor settings")
def update_site_settings(
    payload: SiteSettingsPayload,
    current_user: User = Depends(require_permission("page:update")),
    db: Session = Depends(get_db),
) -> SiteSettingsResponse:
    setting = get_or_create_site_settings(db)
    setting.theme_config = payload.theme.model_dump()
    setting.app_shell_config = payload.app_shell.model_dump()
    setting.default_navigation = payload.default_navigation.model_dump()
    setting.route_bindings = [item.model_dump() for item in payload.route_bindings]
    setting.legal_documents = payload.legal_documents.model_dump()
    setting.updated_by = current_user.id
    db.commit()
    db.refresh(setting)
    return build_site_settings_response(setting)


@router.get("/site-settings/published", response_model=SiteSettingsResponse, summary="Get published site settings")
def get_published_site_settings(db: Session = Depends(get_db)) -> SiteSettingsResponse:
    return build_site_settings_response(get_or_create_site_settings(db))


@router.get("", response_model=PaginatedResponse[PageResponse], summary="List pages")
def list_pages(
    keyword: str | None = Query(default=None),
    status: str | None = Query(default=None),
    terminal_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    _: User = Depends(require_permission("page:read")),
    db: Session = Depends(get_db),
) -> PaginatedResponse[PageResponse]:
    seed_demo_storefront(db)
    db.commit()
    stmt = select(Page)
    if keyword:
        stmt = stmt.where(or_(Page.name.ilike(f"%{keyword}%"), Page.slug.ilike(f"%{keyword}%")))
    if status:
        stmt = stmt.where(Page.status == status)
    if terminal_type:
        stmt = stmt.where(Page.terminal_type == terminal_type)
    stmt = apply_sorting(stmt, Page, sort_by, sort_order, {"id", "name", "slug", "status", "version", "terminal_type", "updated_at", "created_at"})
    total, items = paginate_query(stmt, db, page, page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/by-slug", response_model=PageResponse, summary="Get page details by slug")
def get_page_by_slug_query(
    slug: str = Query(...),
    _: User = Depends(require_permission("page:read")),
    db: Session = Depends(get_db),
) -> Page:
    page = db.scalar(select(Page).where(Page.slug == slug))
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    return page


@router.post("/{page_id}/preview-session", response_model=PagePreviewSessionResponse, summary="Create draft preview session")
def create_page_preview_session(
    page_id: int,
    _: User = Depends(require_permission("page:update")),
    db: Session = Depends(get_db),
) -> PagePreviewSessionResponse:
    page = db.get(Page, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    setting = get_or_create_page_preview_settings(db)
    ttl_seconds = max(setting.preview_token_ttl_seconds, 300)
    preview_token = uuid4().hex
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)
    payload = build_preview_session_payload(page, expires_at)
    set_json(f"page_preview:{preview_token}", payload, ttl_seconds=ttl_seconds)
    return PagePreviewSessionResponse(
        preview_token=preview_token,
        expires_at=expires_at,
        preview_path=build_preview_path(preview_token),
        preview_url=build_preview_url(setting.h5_base_url, preview_token),
        page_id=page.id,
        slug=page.slug,
    )


@router.get("/preview/{preview_token}", summary="Get draft preview page payload")
def get_preview_page(preview_token: str, db: Session = Depends(get_db)) -> dict:
    cached = get_json(f"page_preview:{preview_token}")
    if cached is None:
        raise HTTPException(status_code=404, detail="Preview session not found or expired")
    page_id = cached.get("page_id")
    expires_at_raw = cached.get("expires_at")
    if not isinstance(page_id, int) or not isinstance(expires_at_raw, str):
        raise HTTPException(status_code=404, detail="Preview session payload is invalid")
    page = db.get(Page, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Preview page not found")
    try:
        expires_at = datetime.fromisoformat(expires_at_raw)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Preview session payload is invalid") from exc
    return build_preview_page_payload(page, expires_at)


@router.post("", response_model=PageResponse, summary="Create a page")
def create_page(payload: PageCreate, current_user: User = Depends(require_permission("page:create")), db: Session = Depends(get_db)) -> Page:
    duplicate = db.scalar(select(Page).where(Page.slug == payload.slug))
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Page slug already exists")
    page = Page(
        name=payload.name,
        slug=payload.slug,
        terminal_type=payload.terminal_type,
        page_schema=payload.page_schema,
        navigation=payload.navigation,
        created_by=current_user.id,
    )
    db.add(page)
    db.commit()
    db.refresh(page)
    return page


@router.post("/from-template", response_model=PageResponse, summary="Create a page from template")
def create_page_from_template(
    payload: PageFromTemplateRequest,
    current_user: User = Depends(require_permission("page:create")),
    db: Session = Depends(get_db),
) -> Page:
    template = db.get(PageTemplate, payload.template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Template not found")
    duplicate = db.scalar(select(Page).where(Page.slug == payload.slug))
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Page slug already exists")
    page = Page(
        name=payload.page_name,
        slug=payload.slug,
        terminal_type=payload.terminal_type,
        page_schema=dict(template.template_schema),
        navigation=dict(template.template_navigation) if template.template_navigation else None,
        created_by=current_user.id,
    )
    db.add(page)
    db.commit()
    db.refresh(page)
    return page


@router.get("/{page_id}", response_model=PageResponse, summary="Get page details")
def get_page(page_id: int, _: User = Depends(require_permission("page:read")), db: Session = Depends(get_db)) -> Page:
    page = db.get(Page, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    return page


@router.get("/{page_id}/navigation", response_model=PageNavigationPayload, summary="Get page navigation config")
def get_page_navigation(
    page_id: int,
    _: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> PageNavigationPayload:
    page = db.get(Page, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    return PageNavigationPayload(**(page.navigation or {}))


@router.get("/{page_id}/navigation/published", response_model=PageNavigationPayload, summary="Get published page navigation config")
def get_published_page_navigation(page_id: int, db: Session = Depends(get_db)) -> PageNavigationPayload:
    page = db.get(Page, page_id)
    if page is None or page.status != PageStatus.published:
        raise HTTPException(status_code=404, detail="Published page not found")
    return PageNavigationPayload(**(page.published_navigation or page.navigation or {}))


@router.put("/{page_id}", response_model=PageResponse, summary="Replace a page and page_schema")
@router.patch("/{page_id}", response_model=PageResponse, summary="Update a page and page_schema")
def update_page(page_id: int, payload: PageUpdate, _: User = Depends(require_permission("page:update")), db: Session = Depends(get_db)) -> Page:
    page = db.get(Page, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    if payload.slug:
        duplicate = db.scalar(select(Page).where(Page.slug == payload.slug, Page.id != page.id))
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Page slug already exists")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(page, key, value)
    flag_modified(page, "page_schema")
    if payload.navigation is not None:
        flag_modified(page, "navigation")
    page.version += 1
    db.commit()
    db.refresh(page)
    return page


@router.put("/{page_id}/navigation", response_model=PageNavigationPayload, summary="Save page navigation config")
def update_page_navigation(
    page_id: int,
    payload: PageNavigationPayload,
    _: User = Depends(require_permission("page:update")),
    db: Session = Depends(get_db),
) -> PageNavigationPayload:
    page = db.get(Page, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    page.navigation = payload.model_dump()
    page.version += 1
    db.commit()
    return payload


@router.delete("/{page_id}", response_model=dict[str, str], summary="Remove a page")
@admin_router.delete("/{page_id}", response_model=dict[str, str], summary="Remove a page")
def delete_page(page_id: int, _: User = Depends(require_permission("page:update")), db: Session = Depends(get_db)) -> dict[str, str]:
    page = db.get(Page, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    ensure_page_can_be_removed(page, db)
    delete_keys(f"published_page:{page.id}", f"published_page:slug:{page.slug}", f"published_page:slug:{page.published_slug or page.slug}")
    db.delete(page)
    db.commit()
    return {"detail": "Page removed"}


@router.post("/{page_id}/publish", response_model=PageResponse, summary="Publish a page")
def publish_page(page_id: int, _: User = Depends(require_permission("page:publish")), db: Session = Depends(get_db)) -> Page:
    page = db.get(Page, page_id)
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    old_published_slug = page.published_slug or page.slug
    page.published_schema = page.page_schema
    page.published_navigation = page.navigation
    page.published_slug = page.slug
    page.status = PageStatus.published
    page.published_at = datetime.now(timezone.utc)
    page.version += 1
    flag_modified(page, "published_schema")
    flag_modified(page, "published_navigation")
    db.commit()
    db.refresh(page)
    payload = build_published_page_payload(page)
    delete_keys(f"published_page:{page.id}", f"published_page:slug:{old_published_slug}", f"published_page:slug:{payload['slug']}")
    set_json(f"published_page:{page.id}", payload)
    set_json(f"published_page:slug:{payload['slug']}", payload)
    return page


@router.get("/{page_id}/published", summary="Get published page schema with Redis cache")
def get_published_page(page_id: int, _: User = Depends(get_current_active_user), db: Session = Depends(get_db)) -> dict:
    cached = get_json(f"published_page:{page_id}")
    if cached:
        return {"source": "cache", **cached}
    page = db.get(Page, page_id)
    if page is None or page.published_schema is None:
        raise HTTPException(status_code=404, detail="Published page not found")
    payload = build_published_page_payload(page)
    set_json(f"published_page:{page.id}", payload)
    set_json(f"published_page:slug:{payload['slug']}", payload)
    return {"source": "database", **payload}


@router.get("/published/by-slug/{slug}", summary="Get published page schema by slug")
def get_published_page_by_slug(slug: str, db: Session = Depends(get_db)) -> dict:
    cached = get_json(f"published_page:slug:{slug}")
    if cached:
        return {"source": "cache", **cached}
    page = db.scalar(
        select(Page).where(
            Page.status == PageStatus.published,
            or_(Page.published_slug == slug, (Page.published_slug.is_(None) & (Page.slug == slug))),
        )
    )
    if page is None or page.published_schema is None:
        raise HTTPException(status_code=404, detail="Published page not found")
    payload = build_published_page_payload(page)
    set_json(f"published_page:{page.id}", payload)
    set_json(f"published_page:slug:{payload['slug']}", payload)
    return {"source": "database", **payload}
