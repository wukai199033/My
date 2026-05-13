from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

VALID_COMPONENT_TYPES = {
    "Page",
    "Banner",
    "Carousel",
    "ActivityFloorNav",
    "ProductList",
    "PromotionZone",
    "SeckillZone",
    "Text",
    "Image",
    "Tag",
    "ScrollNotice",
    "CountdownTimer",
    "BottomNavigation",
    "PaymentButton",
    "FreightCalculator",
    "Button",
    "ImageUpload",
    "Form",
    "Input",
    "Textarea",
    "Radio",
    "Checkbox",
    "Select",
    "FormInput",
    "FormTextarea",
    "FormRadio",
    "FormCheckbox",
    "FormSelect",
    "FormImageUpload",
    "CategoryPage",
    "CustomerServiceButton",
    "SearchBar",
    "Spacer",
    "Grid",
    "CouponCard",
    "CouponBanner",
    "ProductImages",
    "ProductPrice",
    "ProductSpecSelector",
    "ProductDetailCore",
    "AddToCartButton",
    "CartIcon",
    "CartList",
    "UserMenu",
    "OrderList",
    "OrderDetailCore",
    "CheckoutCore",
    "PointsMallCore",
    "PointsProductDetailCore",
    "PointsCheckoutCore",
    "PointsRecordsCore",
    "AfterSaleList",
    "CouponCenter",
    "FavoritesList",
    "AddressBook",
    "AfterSaleDetailCore",
    "AfterSaleApplyForm",
    "ReturnShipmentForm",
    "AddressEditor",
    "ReviewSubmitCore",
    "ProfileEditor",
    "ProductReviews",
    "ReviewSubmit",
    "ReviewSubmitForm",
    "FeedbackForm",
    "LoginPanel",
    "LikeButton",
    "AfterSaleEntry",
    "AfterSaleProgress",
    "QuickEntryGrid",
    "ServiceGuaranteeBar",
}
STYLE_WHITELIST = {"width", "height", "minHeight", "marginTop", "marginBottom", "padding", "backgroundColor", "color", "borderRadius", "fontSize", "fontWeight", "textAlign", "display", "gap"}


def validate_navigation_config(value: dict[str, Any]) -> dict[str, Any]:
    tabs = value.get("tabs", [])
    if not isinstance(tabs, list):
        raise ValueError("navigation.tabs must be an array")
    for index, tab in enumerate(tabs):
        if not isinstance(tab, dict):
            raise ValueError(f"navigation.tabs[{index}] must be an object")
        if not tab.get("label"):
            raise ValueError(f"navigation.tabs[{index}].label is required")
        if not tab.get("icon"):
            raise ValueError(f"navigation.tabs[{index}].icon is required")
        link = tab.get("link", {})
        if not isinstance(link, dict):
            raise ValueError(f"navigation.tabs[{index}].link must be an object")
        if link.get("type") not in {"page", "url", "phone", "miniProgram"}:
            raise ValueError(f"navigation.tabs[{index}].link.type is invalid")
        if not link.get("value"):
            raise ValueError(f"navigation.tabs[{index}].link.value is required")
    return value


def validate_link_config(link: dict[str, Any], *, field_name: str) -> None:
    if link.get("type") not in {"page", "url", "phone", "miniProgram"}:
        raise ValueError(f"{field_name}.type is invalid")
    if not link.get("value"):
        raise ValueError(f"{field_name}.value is required")


def validate_page_node(node: dict[str, Any], seen_ids: set[str], *, is_root: bool) -> None:
    required_fields = {"id", "type", "props", "style", "layout", "children"}
    missing = required_fields.difference(node.keys())
    if missing:
        raise ValueError(f"page_schema node missing fields: {sorted(missing)}")
    node_id = node["id"]
    if node_id in seen_ids:
        raise ValueError(f"duplicate component id: {node_id}")
    seen_ids.add(node_id)
    node_type = node["type"]
    if node_type not in VALID_COMPONENT_TYPES:
        raise ValueError(f"unsupported component type: {node_type}")
    if is_root and node_type != "Page":
        raise ValueError("page root node must be type 'Page'")
    if not is_root and node_type == "Page":
        raise ValueError("nested 'Page' components are not allowed")
    for key in node.get("style", {}):
        if key not in STYLE_WHITELIST:
            raise ValueError(f"style property '{key}' is not allowed")
    children = node.get("children")
    if not isinstance(children, list):
        raise ValueError("children must be an array")
    layout = node.get("layout", {})
    if not isinstance(layout, dict):
        raise ValueError("layout must be an object")
    if node_type == "PaymentButton":
        props = node.get("props", {})
        if props.get("paymentChannel") not in {"wechat_pay", "alipay"}:
            raise ValueError("PaymentButton.paymentChannel must be 'wechat_pay' or 'alipay'")
        order_source = props.get("orderSource", {})
        mode = order_source.get("mode")
        if mode not in {"current_order", "custom_amount"}:
            raise ValueError("PaymentButton.orderSource.mode must be 'current_order' or 'custom_amount'")
        if mode == "custom_amount" and not order_source.get("customAmount"):
            raise ValueError("PaymentButton.orderSource.customAmount is required for custom_amount mode")
        if not props.get("successRedirect"):
            raise ValueError("PaymentButton.successRedirect is required")
    if node_type == "Image" and not node.get("props", {}).get("src"):
        raise ValueError("Image.props.src is required")
    if node_type == "Text" and not node.get("props", {}).get("text"):
        raise ValueError("Text.props.text is required")
    if node_type == "Tag":
        tag_props = node.get("props", {})
        if tag_props.get("tagSource") not in {"manual", "library"}:
            raise ValueError("Tag.props.tagSource must be 'manual' or 'library'")
        if tag_props.get("tagSource") == "manual" and not tag_props.get("text"):
            raise ValueError("Tag.props.text is required when tagSource is manual")
        if tag_props.get("tagSource") == "library" and tag_props.get("libraryTagId") in {None, ""}:
            raise ValueError("Tag.props.libraryTagId is required when tagSource is library")
        if tag_props.get("size") not in {"small", "middle", "large"}:
            raise ValueError("Tag.props.size is invalid")
        if tag_props.get("shape") not in {"default", "round"}:
            raise ValueError("Tag.props.shape is invalid")
    if node_type == "ScrollNotice":
        notice_props = node.get("props", {})
        if notice_props.get("source") not in {"manual", "api"}:
            raise ValueError("ScrollNotice.props.source must be 'manual' or 'api'")
        if notice_props.get("direction") not in {"left", "up"}:
            raise ValueError("ScrollNotice.props.direction is invalid")
        if notice_props.get("speed") is not None and (not isinstance(notice_props.get("speed"), int) or notice_props.get("speed") <= 0):
            raise ValueError("ScrollNotice.props.speed must be a positive integer")
        messages = notice_props.get("messages", [])
        if notice_props.get("source") == "manual":
            if not isinstance(messages, list) or not messages:
                raise ValueError("ScrollNotice.props.messages must be a non-empty array when source is manual")
            for index, message in enumerate(messages):
                if not isinstance(message, dict) or not message.get("text"):
                    raise ValueError(f"ScrollNotice.props.messages[{index}].text is required")
                if message.get("link"):
                    validate_link_config(message["link"], field_name=f"ScrollNotice.props.messages[{index}].link")
    if node_type == "BottomNavigation":
        nav_props = node.get("props", {})
        if nav_props.get("source") not in {"manual", "page"}:
            raise ValueError("BottomNavigation.props.source must be 'manual' or 'page'")
        if nav_props.get("source") == "page" and nav_props.get("pageId") in {None, ""}:
            raise ValueError("BottomNavigation.props.pageId is required when source is page")
        if nav_props.get("source") == "manual":
            validate_navigation_config(
                {
                    "tabs": nav_props.get("tabs", []),
                    "activeColor": nav_props.get("activeColor"),
                    "inactiveColor": nav_props.get("inactiveColor"),
                    "defaultActive": nav_props.get("defaultActive"),
                    "backgroundColor": nav_props.get("backgroundColor"),
                }
            )
    if node_type == "SearchBar" and not node.get("props", {}).get("placeholder"):
        raise ValueError("SearchBar.props.placeholder is required")
    if node_type == "Spacer":
        spacer_height = node.get("props", {}).get("height") or node.get("style", {}).get("height")
        if not spacer_height:
            raise ValueError("Spacer requires props.height or style.height")
    if node_type == "Grid":
        columns = node.get("props", {}).get("columns")
        if columns not in {1, 2, 3, 4}:
            raise ValueError("Grid.props.columns must be one of 1, 2, 3, 4")
        if not children:
            raise ValueError("Grid must contain children")
    if node_type in {"Banner", "Carousel"} and not isinstance(node.get("props", {}).get("slides", []), list):
        raise ValueError(f"{node_type}.props.slides must be an array")
    if node_type == "ActivityFloorNav":
        floor_nav_props = node.get("props", {})
        items = floor_nav_props.get("items", [])
        if not isinstance(items, list) or not items:
            raise ValueError("ActivityFloorNav.props.items must be a non-empty array")
        for index, item in enumerate(items):
            if not isinstance(item, dict) or not item.get("label"):
                raise ValueError(f"ActivityFloorNav.props.items[{index}].label is required")
            if not item.get("targetId"):
                raise ValueError(f"ActivityFloorNav.props.items[{index}].targetId is required")
    if node_type == "ProductList":
        product_list_props = node.get("props", {})
        limit = product_list_props.get("limit")
        if limit is not None and (not isinstance(limit, int) or limit <= 0):
            raise ValueError("ProductList.props.limit must be a positive integer")
        data_source = product_list_props.get("dataSource")
        if data_source is not None and data_source not in {"newest", "category", "recommend", "manual", "promotion", "seckill"}:
            raise ValueError("ProductList.props.dataSource is invalid")
        badge_display = product_list_props.get("badgeDisplay")
        if badge_display is not None and badge_display not in {"auto", "none", "promotion", "seckill", "all"}:
            raise ValueError("ProductList.props.badgeDisplay is invalid")
        price_display = product_list_props.get("priceDisplay")
        if price_display is not None and price_display not in {"default", "promotion", "seckill", "best"}:
            raise ValueError("ProductList.props.priceDisplay is invalid")
    if node_type in {"PromotionZone", "SeckillZone"}:
        zone_props = node.get("props", {})
        limit = zone_props.get("limit")
        if limit is not None and (not isinstance(limit, int) or limit <= 0):
            raise ValueError(f"{node_type}.props.limit must be a positive integer")
        columns = zone_props.get("columns", 2)
        if columns not in {2, 3, 4}:
            raise ValueError(f"{node_type}.props.columns must be one of 2, 3, 4")
        badge_display = zone_props.get("badgeDisplay")
        if badge_display is not None and badge_display not in {"auto", "none", "promotion", "seckill", "all"}:
            raise ValueError(f"{node_type}.props.badgeDisplay is invalid")
        price_display = zone_props.get("priceDisplay")
        if price_display is not None and price_display not in {"default", "promotion", "seckill", "best"}:
            raise ValueError(f"{node_type}.props.priceDisplay is invalid")
        cover_link = zone_props.get("coverLink")
        if cover_link:
            validate_link_config(cover_link, field_name=f"{node_type}.props.coverLink")
        more_link = zone_props.get("moreLink")
        if more_link:
            validate_link_config(more_link, field_name=f"{node_type}.props.moreLink")
    if node_type == "CountdownTimer":
        if not node.get("props", {}).get("endTime"):
            raise ValueError("CountdownTimer.props.endTime is required")
    if node_type == "FreightCalculator":
        template_id = node.get("props", {}).get("templateId")
        if template_id in {None, ""}:
            raise ValueError("FreightCalculator.props.templateId is required")
    if node_type == "Button":
        button_props = node.get("props", {})
        if not button_props.get("text"):
            raise ValueError("Button.props.text is required")
        link = button_props.get("link", {})
        if link and link.get("type") not in {"page", "url", "phone", "miniProgram"}:
            raise ValueError("Button.props.link.type is invalid")
        if link:
            validate_link_config(link, field_name="Button.props.link")
    if node_type == "ImageUpload":
        upload_props = node.get("props", {})
        if not upload_props.get("label"):
            raise ValueError("ImageUpload.props.label is required")
        max_count = upload_props.get("maxCount")
        if max_count is not None and (not isinstance(max_count, int) or max_count <= 0):
            raise ValueError("ImageUpload.props.maxCount must be a positive integer")
        max_size = upload_props.get("maxSize")
        if max_size is not None and (not isinstance(max_size, int | float) or max_size <= 0):
            raise ValueError("ImageUpload.props.maxSize must be a positive number")
    if node_type == "Form":
        submit_text = node.get("props", {}).get("submitText")
        if submit_text in {None, ""}:
            raise ValueError("Form.props.submitText is required")
    if node_type in {"Input", "Textarea", "Radio", "Checkbox", "Select", "FormInput", "FormTextarea", "FormRadio", "FormCheckbox", "FormSelect", "FormImageUpload"}:
        field_props = node.get("props", {})
        if not field_props.get("label"):
            raise ValueError(f"{node_type}.props.label is required")
        if not field_props.get("name"):
            raise ValueError(f"{node_type}.props.name is required")
        if node_type in {"Radio", "Checkbox", "Select", "FormRadio", "FormCheckbox", "FormSelect"} and not isinstance(
            field_props.get("options", []), list
        ):
            raise ValueError(f"{node_type}.props.options must be an array")
        if node_type in {"Select", "FormSelect"} and field_props.get("mode") not in {"single", "multiple"}:
            raise ValueError("FormSelect.props.mode must be 'single' or 'multiple'")
        if node_type == "FormImageUpload":
            max_images = field_props.get("maxImages")
            if max_images is not None and (not isinstance(max_images, int) or max_images <= 0):
                raise ValueError("FormImageUpload.props.maxImages must be a positive integer")
    if node_type == "CategoryPage":
        show_mode = node.get("props", {}).get("showMode")
        if show_mode not in {"tabs", "grid", "list"}:
            raise ValueError("CategoryPage.props.showMode is invalid")
    if node_type == "CustomerServiceButton":
        position = node.get("props", {}).get("position")
        if position not in {"left-bottom", "right-bottom"}:
            raise ValueError("CustomerServiceButton.props.position is invalid")
    if node_type == "CouponCard" and node.get("props", {}).get("couponTemplateId") in {None, ""}:
        raise ValueError("CouponCard.props.couponTemplateId is required")
    if node_type == "CouponBanner" and not node.get("props", {}).get("couponCode"):
        raise ValueError("CouponBanner.props.couponCode is required")
    if node_type in {"ProductImages", "ProductPrice", "ProductSpecSelector", "AddToCartButton", "ProductReviews", "ReviewSubmit", "ReviewSubmitForm"}:
        product_props = node.get("props", {})
        if product_props.get("productSource") not in {"current", "fixed"}:
            raise ValueError(f"{node_type}.props.productSource must be 'current' or 'fixed'")
        if product_props.get("productSource") == "fixed" and product_props.get("productId") in {None, ""}:
            raise ValueError(f"{node_type}.props.productId is required when productSource is fixed")
    if node_type == "ProductReviews":
        review_props = node.get("props", {})
        sort_by = review_props.get("sortBy", "newest")
        if sort_by not in {"newest", "hot"}:
            raise ValueError("ProductReviews.props.sortBy must be 'newest' or 'hot'")
        page_size = review_props.get("pageSize")
        if page_size is not None and (not isinstance(page_size, int) or page_size <= 0):
            raise ValueError("ProductReviews.props.pageSize must be a positive integer")
    if node_type in {"ReviewSubmit", "ReviewSubmitForm"}:
        review_form_props = node.get("props", {})
        max_images = review_form_props.get("maxImages")
        if max_images is not None and (not isinstance(max_images, int) or max_images <= 0):
            raise ValueError("ReviewSubmitForm.props.maxImages must be a positive integer")
        success_redirect = review_form_props.get("successRedirect")
        if success_redirect:
            if not isinstance(success_redirect, dict):
                raise ValueError("ReviewSubmitForm.props.successRedirect must be an object")
            validate_link_config(success_redirect, field_name="ReviewSubmitForm.props.successRedirect")
    if node_type == "AfterSaleEntry":
        entry_props = node.get("props", {})
        if not entry_props.get("title"):
            raise ValueError("AfterSaleEntry.props.title is required")
        supported_types = entry_props.get("supportedTypes", [])
        if supported_types and not isinstance(supported_types, list):
            raise ValueError("AfterSaleEntry.props.supportedTypes must be an array")
    if node_type == "AfterSaleProgress":
        progress_props = node.get("props", {})
        if progress_props.get("showLogisticsMap") is not None and not isinstance(progress_props.get("showLogisticsMap"), bool):
            raise ValueError("AfterSaleProgress.props.showLogisticsMap must be a boolean")
        if progress_props.get("showRefundTimeline") is not None and not isinstance(progress_props.get("showRefundTimeline"), bool):
            raise ValueError("AfterSaleProgress.props.showRefundTimeline must be a boolean")
    if node_type == "FeedbackForm":
        feedback_props = node.get("props", {})
        feedback_types = feedback_props.get("feedbackTypes", [])
        if feedback_types and not isinstance(feedback_types, list):
            raise ValueError("FeedbackForm.props.feedbackTypes must be an array")
        max_images = feedback_props.get("maxImages")
        if max_images is not None and (not isinstance(max_images, int) or max_images <= 0):
            raise ValueError("FeedbackForm.props.maxImages must be a positive integer")
    if node_type == "LikeButton":
        like_props = node.get("props", {})
        if like_props.get("targetType", "review") not in {"review", "product", "post"}:
            raise ValueError("LikeButton.props.targetType is invalid")
        if like_props.get("icon") not in {None, "heart", "thumb"}:
            raise ValueError("LikeButton.props.icon is invalid")
    if node_type == "QuickEntryGrid":
        quick_grid_props = node.get("props", {})
        if quick_grid_props.get("variant", "card") not in {"simple", "card", "outline", "brand"}:
            raise ValueError("QuickEntryGrid.props.variant must be one of simple, card, outline, brand")
        columns = quick_grid_props.get("columns", 4)
        if columns not in {2, 3, 4}:
            raise ValueError("QuickEntryGrid.props.columns must be one of 2, 3, 4")
        items = quick_grid_props.get("items", [])
        if not isinstance(items, list) or not items:
            raise ValueError("QuickEntryGrid.props.items must be a non-empty array")
        for index, item in enumerate(items):
            if not isinstance(item, dict) or not item.get("label"):
                raise ValueError(f"QuickEntryGrid.props.items[{index}].label is required")
            if item.get("badgeTone") not in {None, "", "red", "gold", "blue", "green", "dark"}:
                raise ValueError(f"QuickEntryGrid.props.items[{index}].badgeTone is invalid")
            unread_count = item.get("unreadCount")
            if unread_count not in {None, ""} and (not isinstance(unread_count, int) or unread_count < 0):
                raise ValueError(f"QuickEntryGrid.props.items[{index}].unreadCount must be a non-negative integer")
            if item.get("link"):
                validate_link_config(item["link"], field_name=f"QuickEntryGrid.props.items[{index}].link")
    if node_type == "ServiceGuaranteeBar":
        service_props = node.get("props", {})
        if service_props.get("variant", "card") not in {"simple", "card", "outline", "brand"}:
            raise ValueError("ServiceGuaranteeBar.props.variant must be one of simple, card, outline, brand")
        columns = service_props.get("columns", 4)
        if columns not in {2, 3, 4}:
            raise ValueError("ServiceGuaranteeBar.props.columns must be one of 2, 3, 4")
        items = service_props.get("items", [])
        if not isinstance(items, list) or not items:
            raise ValueError("ServiceGuaranteeBar.props.items must be a non-empty array")
        for index, item in enumerate(items):
            if not isinstance(item, dict) or not item.get("title"):
                raise ValueError(f"ServiceGuaranteeBar.props.items[{index}].title is required")
            if item.get("action", "none") not in {"none", "modal", "contactService", "navigate"}:
                raise ValueError(f"ServiceGuaranteeBar.props.items[{index}].action is invalid")
            if item.get("action") == "navigate":
                if not item.get("link"):
                    raise ValueError(f"ServiceGuaranteeBar.props.items[{index}].link is required when action is navigate")
                validate_link_config(item["link"], field_name=f"ServiceGuaranteeBar.props.items[{index}].link")
    for child in children:
        validate_page_node(child, seen_ids, is_root=False)


class PageCreate(BaseModel):
    name: str
    slug: str
    terminal_type: str = Field(default="web", description="web | mobile | miniapp")
    page_schema: dict[str, Any] = Field(description="Tree JSON with root Page node. Each node needs id, type, props, style, layout, and children.")
    navigation: dict[str, Any] | None = None

    @field_validator("page_schema")
    @classmethod
    def validate_schema(cls, value: dict[str, Any]) -> dict[str, Any]:
        validate_page_node(deepcopy(value), set(), is_root=True)
        return value

    @field_validator("navigation")
    @classmethod
    def validate_navigation(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is not None:
            return validate_navigation_config(deepcopy(value))
        return value


class PageUpdate(BaseModel):
    name: str | None = None
    slug: str | None = None
    terminal_type: str | None = None
    page_schema: dict[str, Any] | None = None
    navigation: dict[str, Any] | None = None

    @field_validator("page_schema")
    @classmethod
    def validate_schema(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is not None:
            validate_page_node(deepcopy(value), set(), is_root=True)
        return value

    @field_validator("navigation")
    @classmethod
    def validate_navigation(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is not None:
            return validate_navigation_config(deepcopy(value))
        return value


class PageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str
    terminal_type: str
    status: str
    version: int
    page_schema: dict[str, Any]
    navigation: dict[str, Any] | None = None
    published_slug: str | None = None
    published_navigation: dict[str, Any] | None = None
    published_schema: dict[str, Any] | None = None
    published_at: datetime | None = None
    created_by: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PagePreviewSettingsResponse(BaseModel):
    h5_base_url: str | None = None
    preview_token_ttl_seconds: int = 1800


class PagePreviewSettingsUpdate(BaseModel):
    h5_base_url: str | None = None
    preview_token_ttl_seconds: int = Field(default=1800, ge=300, le=86400)


class PagePreviewSessionResponse(BaseModel):
    preview_token: str
    expires_at: datetime
    preview_path: str
    preview_url: str | None = None
    page_id: int
    slug: str


class PageNavigationLink(BaseModel):
    type: str
    value: str


class PageNavigationTab(BaseModel):
    label: str
    icon: str
    link: PageNavigationLink


class PageNavigationPayload(BaseModel):
    tabs: list[PageNavigationTab] = Field(default_factory=list)
    activeColor: str = "#1677ff"
    inactiveColor: str = "#8c8c8c"
    defaultActive: int = 0
    backgroundColor: str = "#ffffff"

    @field_validator("tabs")
    @classmethod
    def validate_tabs(cls, value: list[PageNavigationTab]) -> list[PageNavigationTab]:
        validate_navigation_config({"tabs": [item.model_dump() for item in value]})
        return value


class SiteRouteBindingPayload(BaseModel):
    key: str
    path: str
    slug: str
    title: str
    enabled: bool = True


class SiteThemePayload(BaseModel):
    primaryColor: str = "#ee0a24"
    accentColor: str = "#ff6b6b"
    pageBackground: str = "#f5f5f5"
    cardBackground: str = "#ffffff"
    textColor: str = "#1f2329"
    mutedTextColor: str = "#8c8c8c"


class SiteAppShellPayload(BaseModel):
    showHeader: bool = False
    headerTitle: str = "Youzan Lite"
    headerBackground: str = "#ffffff"
    headerTextColor: str = "#1f2329"
    showGlobalCustomerService: bool = True


class SiteLegalDocumentItemPayload(BaseModel):
    title: str
    content: str


class SiteLegalDocumentsPayload(BaseModel):
    userAgreement: SiteLegalDocumentItemPayload
    privacyPolicy: SiteLegalDocumentItemPayload
    platformServiceTerms: SiteLegalDocumentItemPayload


class SiteSettingsPayload(BaseModel):
    theme: SiteThemePayload = Field(default_factory=SiteThemePayload)
    app_shell: SiteAppShellPayload = Field(default_factory=SiteAppShellPayload)
    default_navigation: PageNavigationPayload = Field(default_factory=PageNavigationPayload)
    route_bindings: list[SiteRouteBindingPayload] = Field(default_factory=list)
    legal_documents: SiteLegalDocumentsPayload

    @field_validator("route_bindings")
    @classmethod
    def validate_route_bindings(cls, value: list[SiteRouteBindingPayload]) -> list[SiteRouteBindingPayload]:
        seen_paths: set[str] = set()
        seen_slugs: set[str] = set()
        for item in value:
            normalized_path = item.path.strip()
            normalized_slug = item.slug.strip()
            if not normalized_path.startswith("/pages/"):
                raise ValueError("route_bindings.path must start with /pages/")
            if normalized_path in seen_paths:
                raise ValueError(f"duplicate route binding path: {normalized_path}")
            if normalized_slug in seen_slugs:
                raise ValueError(f"duplicate route binding slug: {normalized_slug}")
            seen_paths.add(normalized_path)
            seen_slugs.add(normalized_slug)
        return value


class SiteSettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    theme: SiteThemePayload
    app_shell: SiteAppShellPayload
    default_navigation: PageNavigationPayload
    route_bindings: list[SiteRouteBindingPayload]
    legal_documents: SiteLegalDocumentsPayload
    updated_at: datetime | None = None


class TemplateCreateRequest(BaseModel):
    name: str
    description: str | None = None
    source_page_id: int | None = None
    preview_image: str | None = None
    page_schema: dict[str, Any] | None = None
    template_navigation: dict[str, Any] | None = None
    category: str | None = None
    variant: str | None = None
    is_system: bool = False


class TemplateUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    preview_image: str | None = None
    page_schema: dict[str, Any] | None = None
    template_navigation: dict[str, Any] | None = None
    category: str | None = None
    variant: str | None = None
    is_system: bool | None = None


class TemplateInstantiateRequest(BaseModel):
    name: str | None = None
    slug: str | None = None
    terminal_type: str = Field(default="web", description="web | mobile | miniapp")


class PageFromTemplateRequest(BaseModel):
    template_id: int
    page_name: str
    slug: str
    terminal_type: str = Field(default="mobile", description="web | mobile | miniapp")


class TemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str | None = None
    source_page_id: int | None = None
    page_schema: dict[str, Any]
    template_schema: dict[str, Any] | None = None
    template_navigation: dict[str, Any] | None = None
    preview_image: str | None = None
    category: str | None = None
    variant: str | None = None
    is_system: bool = False
    created_by: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
