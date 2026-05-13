from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import Page, PageStatus, SiteSetting

EXPORT_IGNORE_PATTERNS = (
    "node_modules",
    ".git",
    "dist",
    ".idea",
    ".vscode",
    ".DS_Store",
    "*.log",
)


@dataclass
class ClientExportBundle:
    archive_path: Path
    file_name: str
    temp_dir: Path
    exported_slugs: list[str]
    api_base_url: str


def _resolve_template_dir() -> Path:
    template_dir = Path(settings.export_client_template_dir).expanduser()
    if not template_dir.is_absolute():
        template_dir = Path.cwd() / template_dir
    template_dir = template_dir.resolve()
    if not template_dir.exists() or not template_dir.is_dir():
        raise HTTPException(status_code=500, detail=f"Client export template directory not found: {template_dir}")
    return template_dir


def resolve_client_export_api_base_url(fallback_base_url: str | None = None) -> str:
    configured = (settings.export_client_api_base_url or "").strip().rstrip("/")
    if not configured:
        configured = (fallback_base_url or "").strip().rstrip("/")
    if not configured:
        raise HTTPException(
            status_code=500,
            detail="EXPORT_CLIENT_API_BASE_URL (or API_BASE_URL) is not configured",
        )
    return configured


def _resolve_published_page_version(page: Page) -> int:
    if page.published_at is not None:
        return int(page.published_at.timestamp() * 1000)
    return page.version


def _load_export_pages(db: Session, slugs: list[str]) -> list[Page]:
    normalized_slugs = [slug.strip() for slug in slugs if slug and slug.strip()]
    stmt = select(Page).where(Page.status == PageStatus.published, Page.published_schema.is_not(None))
    if normalized_slugs:
        stmt = stmt.where(
            or_(
                Page.published_slug.in_(normalized_slugs),
                (Page.published_slug.is_(None) & Page.slug.in_(normalized_slugs)),
            )
        )
    pages = db.scalars(stmt.order_by(Page.updated_at.desc(), Page.id.desc())).all()
    if not pages:
        raise HTTPException(status_code=404, detail="No published pages found for export")

    if normalized_slugs:
        found_slug_set = {page.published_slug or page.slug for page in pages}
        missing_slugs = [slug for slug in normalized_slugs if slug not in found_slug_set]
        if missing_slugs:
            raise HTTPException(status_code=404, detail=f"Published pages not found: {', '.join(missing_slugs)}")
        order_map = {slug: index for index, slug in enumerate(normalized_slugs)}
        pages.sort(key=lambda page: order_map.get(page.published_slug or page.slug, len(order_map)))

    return pages


def _build_page_payloads(pages: list[Page]) -> dict[str, dict]:
    payloads: dict[str, dict] = {}
    for page in pages:
        slug = page.published_slug or page.slug
        payloads[slug] = {
            "id": page.id,
            "slug": slug,
            "terminal_type": page.terminal_type,
            "schema": page.published_schema,
            "navigation": page.published_navigation or page.navigation,
            "version": _resolve_published_page_version(page),
            "published_at": page.published_at.isoformat() if page.published_at else None,
        }
    return payloads


def _write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _render_js_default_export(value: object) -> str:
    return f"export default {json.dumps(value, ensure_ascii=False, indent=2)};\n"


def _render_api_config(api_base_url: str) -> str:
    safe_url = json.dumps(api_base_url, ensure_ascii=False)
    return (
        "const normalizedBaseUrl = "
        f"({safe_url}).replace(/\\/$/, '');\n\n"
        "export const BASE_URL = normalizedBaseUrl;\n"
        "export default BASE_URL;\n"
    )


def _build_site_settings_payload(db: Session) -> dict:
    setting = db.scalar(select(SiteSetting).limit(1))
    if setting is None:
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
    return {
        "theme": setting.theme_config or {},
        "app_shell": setting.app_shell_config or {},
        "default_navigation": setting.default_navigation or {},
        "route_bindings": setting.route_bindings or [],
        "legal_documents": setting.legal_documents or defaults["legal_documents"],
    }


def _inject_export_files(project_dir: Path, api_base_url: str, page_payloads: dict[str, dict], site_settings: dict) -> None:
    config_dir = project_dir / "src" / "config"
    schemas = {slug: payload["schema"] for slug, payload in page_payloads.items()}
    _write_file(config_dir / "schemas.js", _render_js_default_export(schemas))
    _write_file(config_dir / "pagePayloads.js", _render_js_default_export(page_payloads))
    _write_file(config_dir / "api.js", _render_api_config(api_base_url))
    _write_file(config_dir / "site.js", _render_js_default_export(site_settings))


def _create_archive(source_dir: Path, archive_path: Path) -> None:
    with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as zip_file:
        for file_path in source_dir.rglob("*"):
            if file_path.is_dir():
                continue
            relative_path = file_path.relative_to(source_dir)
            zip_file.write(file_path, relative_path.as_posix())


def export_client_bundle(db: Session, slugs: list[str], fallback_api_base_url: str | None = None) -> ClientExportBundle:
    pages = _load_export_pages(db, slugs)
    template_dir = _resolve_template_dir()
    api_base_url = resolve_client_export_api_base_url(fallback_api_base_url)
    page_payloads = _build_page_payloads(pages)
    site_settings = _build_site_settings_payload(db)

    temp_dir = Path(tempfile.mkdtemp(prefix="client-export-"))
    project_dir = temp_dir / "youzan-client"
    shutil.copytree(
        template_dir,
        project_dir,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(*EXPORT_IGNORE_PATTERNS),
    )
    _inject_export_files(project_dir, api_base_url, page_payloads, site_settings)

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    file_name = f"youzan-client-{timestamp}.zip"
    archive_path = temp_dir / file_name
    _create_archive(project_dir, archive_path)
    return ClientExportBundle(
        archive_path=archive_path,
        file_name=file_name,
        temp_dir=temp_dir,
        exported_slugs=list(page_payloads.keys()),
        api_base_url=api_base_url,
    )
