import axios from 'axios';
import { create } from 'zustand';
import { appMessage } from './feedback';

export type SortOrder = 'asc' | 'desc';
export type PaymentChannel = 'wechat_pay' | 'alipay';
export type TerminalType = 'web' | 'mobile' | 'miniapp';
export type BillingType = 'by_piece' | 'by_weight';
export type ComponentType =
  | 'Page'
  | 'Banner'
  | 'Carousel'
  | 'ActivityFloorNav'
  | 'ProductList'
  | 'PromotionZone'
  | 'SeckillZone'
  | 'Text'
  | 'Image'
  | 'Tag'
  | 'ScrollNotice'
  | 'BottomNavigation'
  | 'PaymentButton'
  | 'FreightCalculator'
  | 'Button'
  | 'ImageUpload'
  | 'Form'
  | 'Input'
  | 'Textarea'
  | 'Radio'
  | 'Checkbox'
  | 'Select'
  | 'FormInput'
  | 'FormTextarea'
  | 'FormRadio'
  | 'FormCheckbox'
  | 'FormSelect'
  | 'FormImageUpload'
  | 'CategoryPage'
  | 'CustomerServiceButton'
  | 'SearchBar'
  | 'Spacer'
  | 'Grid'
  | 'CouponCard'
  | 'CouponBanner'
  | 'CountdownTimer'
  | 'ProductImages'
  | 'ProductPrice'
  | 'ProductSpecSelector'
  | 'ProductDetailCore'
  | 'AddToCartButton'
  | 'CartIcon'
  | 'CartList'
  | 'UserMenu'
  | 'OrderList'
  | 'OrderDetailCore'
  | 'CheckoutCore'
  | 'PointsMallCore'
  | 'PointsProductDetailCore'
  | 'PointsCheckoutCore'
  | 'PointsRecordsCore'
  | 'AfterSaleList'
  | 'CouponCenter'
  | 'FavoritesList'
  | 'AddressBook'
  | 'AfterSaleDetailCore'
  | 'AfterSaleApplyForm'
  | 'ReturnShipmentForm'
  | 'AddressEditor'
  | 'ReviewSubmitCore'
  | 'ProfileEditor'
  | 'ProductReviews'
  | 'ReviewSubmit'
  | 'ReviewSubmitForm'
  | 'FeedbackForm'
  | 'LoginPanel'
  | 'LikeButton'
  | 'AfterSaleEntry'
  | 'AfterSaleProgress'
  | 'QuickEntryGrid'
  | 'ServiceGuaranteeBar';

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Role {
  id: number;
  name: string;
  code: string;
}

export interface Permission {
  id: number;
  name: string;
  code: string;
  resource_type?: 'menu' | 'button' | 'api' | string;
  module?: string;
  description?: string | null;
}

export interface LoginPayload {
  username: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface UserProfile {
  id: number;
  username: string;
  email: string;
  phone?: string | null;
  avatar_url?: string | null;
  status: string;
  is_superuser: boolean;
  last_login_at?: string | null;
  roles: Role[];
  permissions?: Permission[];
  security_policy?: UserSecurityPolicy | null;
}

export interface UserSecurityPolicy {
  password_changed_at?: string | null;
  password_expires_at?: string | null;
  must_change_password: boolean;
  password_version: number;
}

export interface UsersListResponse {
  items: UserProfile[];
  total: number;
  page: number;
  page_size: number;
}

export interface UsernameAvailabilityResponse {
  available: boolean;
  suggestion?: string | null;
}

export interface RoleDetail extends Role {
  permissions: Permission[];
  user_count: number;
  description?: string | null;
  is_system: boolean;
}

export interface AuditLogEntry {
  id: number;
  actor_id?: number | null;
  actor_username?: string | null;
  action: string;
  target_type: string;
  target_id?: string | null;
  ip_address?: string | null;
  reason?: string | null;
  detail?: Record<string, unknown> | null;
  created_at: string;
}

export interface BatchUserRolesPayload {
  user_ids: number[];
  role_ids: number[];
  action: 'bind' | 'unbind' | 'replace';
  reason?: string;
}

export interface UpdateUsernamePayload {
  username: string;
  reason?: string;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
  confirm_password: string;
}

export interface RolePayload {
  name: string;
  code: string;
  description?: string;
}

export interface ProductCategory {
  id: number;
  name: string;
  code: string;
  description?: string | null;
  parent_id?: number | null;
  sort_order?: number;
  product_count?: number | null;
  children?: ProductCategory[];
}

export interface ProductCategoryPayload {
  name: string;
  code: string;
  description?: string;
  parent_id?: number | null;
  sort_order?: number;
}

export interface Product {
  id: number;
  category_id?: number | null;
  freight_template_id?: number | null;
  name: string;
  slug: string;
  subtitle?: string | null;
  description?: string | null;
  price: number | string;
  market_price?: number | string | null;
  weight?: number | string;
  stock: number;
  sales_count: number;
  cover_image?: string | null;
  images?: string[] | null;
  status: string;
  is_points_exchange_enabled?: boolean;
  points_exchange_price_type?: 'money' | 'points' | 'money_points';
  points_exchange_points?: number;
  points_exchange_cash_amount?: number | string;
  points_exchange_stock?: number;
  points_exchange_sold_count?: number;
  points_exchange_user_limit?: number | null;
  points_exchange_daily_limit?: number | null;
  points_exchange_weekly_limit?: number | null;
  points_exchange_sort_order?: number;
  points_exchange_description?: string | null;
  points_exchange_recommend?: boolean;
  points_exchange_start_at?: string | null;
  points_exchange_end_at?: string | null;
  sku_count: number;
  promotion_preview?: {
    template_id: number;
    template_name: string;
    goods_scope: 'all' | 'category' | 'products';
    template_type: 'discount' | 'rate' | 'fixed';
    value: number | string;
    min_order_amount: number | string;
    badge_text: string;
    discount_label: string;
    discounted_price: number | string;
  } | null;
  seckill_preview?: {
    activity_id: number;
    status: 'upcoming' | 'ongoing' | 'ended';
    label: string;
    seckill_price: number | string;
    original_price: number | string;
    start_time: string;
    end_time: string;
  } | null;
}

export interface ProductSpecValuePayload {
  id?: number | null;
  value: string;
  sort_order?: number;
}

export interface ProductSpecPayload {
  id?: number | null;
  name: string;
  sort_order?: number;
  values: ProductSpecValuePayload[];
}

export interface ProductSkuSpecSelectionPayload {
  spec_name: string;
  spec_value: string;
}

export interface ProductSkuPayload {
  id?: number | null;
  sku_code?: string | null;
  title?: string | null;
  price: number;
  market_price?: number | null;
  stock: number;
  image?: string | null;
  spec_value_ids?: number[];
  specs: ProductSkuSpecSelectionPayload[];
}

export interface ProductSpecValue extends ProductSpecValuePayload {
  id: number;
  sort_order: number;
}

export interface ProductSpec extends Omit<ProductSpecPayload, 'values'> {
  id: number;
  sort_order: number;
  values: ProductSpecValue[];
}

export interface ProductSkuSpecOption {
  spec_id: number;
  spec_name: string;
  spec_value_id: number;
  spec_value: string;
}

export interface ProductSku {
  id: number;
  product_id: number;
  sku_code: string;
  title?: string | null;
  price: number | string;
  market_price?: number | string | null;
  stock: number;
  image?: string | null;
  is_default: boolean;
  spec_value_ids: number[];
  specs: ProductSkuSpecOption[];
}

export interface ProductDetail extends Product {
  specs: ProductSpec[];
  skus: ProductSku[];
}

export interface ProductPayload {
  category_id?: number | null;
  freight_template_id?: number | null;
  name: string;
  slug: string;
  subtitle?: string;
  description?: string;
  price: number;
  market_price?: number | null;
  weight: number;
  stock: number;
  cover_image?: string;
  images: string[];
  status: string;
  is_points_exchange_enabled?: boolean;
  points_exchange_price_type?: 'money' | 'points' | 'money_points';
  points_exchange_points?: number;
  points_exchange_cash_amount?: number;
  points_exchange_stock?: number;
  points_exchange_user_limit?: number | null;
  points_exchange_daily_limit?: number | null;
  points_exchange_weekly_limit?: number | null;
  points_exchange_sort_order?: number;
  points_exchange_description?: string;
  points_exchange_recommend?: boolean;
  points_exchange_start_at?: string | null;
  points_exchange_end_at?: string | null;
  specs: ProductSpecPayload[];
  skus: ProductSkuPayload[];
}

export interface ProductQuery {
  category_id?: number;
  ids?: number[] | string;
  status?: string;
  keyword?: string;
  recommend?: boolean;
  marketing_source?: 'promotion' | 'seckill';
  sort?: string;
  min_price?: number;
  max_price?: number;
  page?: number;
  page_size?: number;
  sort_by?: string;
  sort_order?: SortOrder;
}

export interface UploadPlaceholderResponse {
  object_key: string;
  upload_url: string;
  public_url: string;
}

export type OrderStatus = 'pending' | 'paid' | 'shipped' | 'completed' | 'closed' | 'refunding' | 'refunded';
export type PaymentStatus = 'pending' | 'success' | 'failed' | 'refund';
export type ShippingStatus = 'unshipped' | 'shipped' | 'received';

export interface OrderItem {
  id: number;
  product_id: number;
  product_name: string;
  sku_code?: string | null;
  sku_image?: string | null;
  sku_specs?: Array<{ spec_name: string; spec_value: string }> | null;
  unit_price: number | string;
  quantity: number;
  subtotal: number | string;
}

export interface Order {
  id: number;
  order_no: string;
  customer_id: number;
  customer_name?: string | null;
  customer_account?: string | null;
  user_id?: number | null;
  promotion_id?: number | null;
  business_type?: 'normal' | 'points_exchange';
  logistics_company_id?: number | null;
  ship_address_id?: number | null;
  status: OrderStatus;
  payment_status: PaymentStatus;
  shipping_status: ShippingStatus;
  total_amount: number | string;
  freight_amount?: number | string;
  discount_amount: number | string;
  payable_amount: number | string;
  points_amount?: number;
  cash_amount?: number | string;
  remark?: string | null;
  tracking_number?: string | null;
  is_waybill_printed: boolean;
  delivery_contact?: string | null;
  delivery_phone?: string | null;
  delivery_province?: string | null;
  delivery_city?: string | null;
  delivery_district?: string | null;
  delivery_detail?: string | null;
  paid_at?: string | null;
  shipped_at?: string | null;
  waybill_printed_at?: string | null;
  refunded_at?: string | null;
  created_at: string;
  updated_at: string;
  logistics_company?: LogisticsCompanyOption | null;
  ship_address?: ShipAddressOption | null;
  items: OrderItem[];
}

export interface OrderListQuery {
  keyword?: string;
  status?: string;
  business_type?: 'normal' | 'points_exchange';
  order_nos?: string;
  logistics_company_id?: number;
  is_waybill_printed?: boolean;
  created_start_at?: string;
  created_end_at?: string;
  shipped_start_at?: string;
  shipped_end_at?: string;
  page?: number;
  page_size?: number;
  sort_by?: 'created_at' | 'updated_at' | 'payable_amount' | 'status' | 'order_no';
  sort_order?: SortOrder;
}

export type AfterSaleType =
  | 'refund_only'
  | 'return_refund'
  | 'exchange'
  | 'reship'
  | 'repair'
  | 'price_guarantee'
  | 'compensation';
export type AfterSaleStatus =
  | 'applied'
  | 'approved'
  | 'wait_return'
  | 'returned'
  | 'checking'
  | 'finished'
  | 'rejected'
  | 'closed';
export type ReturnStatus = 'pending' | 'in_transit' | 'signed' | 'exception';

export interface AfterSaleTypeConfig {
  id: number;
  code: string;
  name: string;
  applicable_categories?: number[] | null;
  validity_days: number;
  evidence_template?: Record<string, unknown> | null;
  status: boolean;
  created_at: string;
  updated_at: string;
}

export interface ReturnWarehouse {
  id: number;
  name: string;
  province_code?: string | null;
  city_code?: string | null;
  district_code?: string | null;
  province?: string | null;
  city?: string | null;
  district?: string | null;
  detail_address?: string | null;
  address: string;
  contact: string;
  phone: string;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export interface AfterSaleLog {
  id: number;
  action: string;
  operator: string;
  content: string;
  from_flow_status?: number | null;
  to_flow_status?: number | null;
  duration_ms?: number | string | null;
  trace_id?: string | null;
  detail?: Record<string, unknown> | null;
  created_at: string;
}

export interface AfterSaleEvidence {
  id: number;
  type: 'image' | 'video';
  url: string;
  ocr_result?: Record<string, unknown> | null;
  created_at: string;
}

export interface RefundRecord {
  id: number;
  order_id: number;
  payment_id?: number | null;
  channel: PaymentChannel | 'bank_card';
  refund_no: string;
  amount: number | string;
  status: 'pending' | 'success' | 'failed';
  finance_payload?: Record<string, unknown> | null;
  remark?: string | null;
  refunded_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AfterSaleListItem {
  id: number;
  after_sale_no: string;
  order_id: number;
  order_item_id: number;
  user_id: number;
  type: AfterSaleType;
  service_type_code?: string | null;
  reason: string;
  description?: string | null;
  images?: string[] | null;
  status: AfterSaleStatus;
  flow_status: number;
  status_version: number;
  trace_id?: string | null;
  refund_amount: number | string;
  compensation_amount: number | string;
  coupon_template_id?: number | null;
  return_logistics_company?: string | null;
  return_tracking_no?: string | null;
  return_status: ReturnStatus;
  return_address_token?: string | null;
  exchange_order_id?: number | null;
  exchange_tracking_no?: string | null;
  handler_id?: number | null;
  handler_note?: string | null;
  system_note?: string | null;
  risk_summary?: Record<string, unknown> | null;
  tags?: string[] | null;
  is_highlighted: boolean;
  return_warehouse_id?: number | null;
  inspection_status?: string | null;
  inspection_tracking_no?: string | null;
  inspection_photos?: string[] | null;
  inspection_note?: string | null;
  inspection_reject_reason?: string | null;
  inspection_sensitive_hit: boolean;
  inspection_operator?: string | null;
  inspection_completed_at?: string | null;
  finished_at?: string | null;
  created_at: string;
  updated_at: string;
  order_no?: string | null;
  customer_name?: string | null;
  customer_account?: string | null;
  product_name?: string | null;
  sku_image?: string | null;
  handler_name?: string | null;
}

export interface AfterSaleDetail extends AfterSaleListItem {
  order: Order;
  order_item: OrderItem;
  logs: AfterSaleLog[];
  evidences: AfterSaleEvidence[];
  refund_records: RefundRecord[];
  return_warehouse?: ReturnWarehouse | null;
  return_address_snapshot?: Record<string, unknown> | null;
  return_tracks?: Array<Record<string, unknown>> | null;
  estimated_refund_arrival_text?: string | null;
}

export interface AfterSaleDashboardMetric {
  label: string;
  value: number | string;
}

export interface AfterSaleDashboard {
  reason_distribution: Array<Record<string, unknown>>;
  return_rate_trend: Array<Record<string, unknown>>;
  refund_efficiency: Array<Record<string, unknown>>;
  staff_rankings: Array<Record<string, unknown>>;
  summary: AfterSaleDashboardMetric[];
  export_url?: string | null;
}

export interface AfterSaleAuditPayload {
  approved: boolean;
  handler_note?: string;
  reject_reason?: string;
  return_warehouse_id?: number;
  compensation_amount?: number;
  coupon_template_id?: number;
}

export interface AfterSaleRefundPayload {
  amount?: number;
  remark?: string;
}

export interface AfterSaleReshipPayload {
  logistics_company_id?: number;
  ship_address_id?: number;
  tracking_number?: string;
  exchange_sku_id?: number;
  remark?: string;
}

export interface AfterSaleQualityInspectPayload {
  passed: boolean;
  tracking_no?: string;
  package_photos: string[];
  note?: string;
  reject_reason?: string;
  refund_amount?: number;
}

export interface AfterSaleTransactionTrace {
  id: number;
  trace_id: string;
  after_sale_id: number;
  branch_name: string;
  branch_status: string;
  payload?: Record<string, unknown> | null;
  rollback_log?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AfterSaleTransactionTraceQuery {
  page?: number;
  page_size?: number;
  after_sale_id?: number;
  trace_id?: string;
  branch_name?: string;
  branch_status?: string;
}

export type ReviewStatus = 'published' | 'hidden';
export type FeedbackStatus = 'submitted' | 'processing' | 'resolved';

export interface AdminReview {
  id: number;
  product_id: number;
  product_name: string;
  order_id: number;
  order_no: string;
  order_item_id: number;
  rating: number;
  content: string;
  images: string[];
  is_anonymous: boolean;
  status: ReviewStatus;
  like_count: number;
  customer_id: number;
  customer_name: string;
  customer_account?: string | null;
  created_at: string;
}

export interface AdminFeedback {
  id: number;
  customer_id: number;
  customer_name: string;
  customer_account?: string | null;
  type: 'suggestion' | 'bug' | 'other';
  content: string;
  images: string[];
  contact?: string | null;
  status: FeedbackStatus;
  created_at: string;
}

export interface AdminReviewLike {
  id: number;
  review_id: number;
  review_content: string;
  like_count: number;
  customer_id: number;
  customer_name: string;
  customer_account?: string | null;
  product_id: number;
  product_name: string;
  sku_id?: number | null;
  sku_code?: string | null;
  spec_summary?: string | null;
  created_at: string;
}

export interface ShipOrderPayload {
  logistics_company_id: number;
  ship_address_id: number;
  tracking_number: string;
}

export interface BatchShipItemPayload {
  order_id: number;
  logistics_company_id?: number;
  tracking_number?: string;
}

export interface BatchShipPayload {
  orders: BatchShipItemPayload[];
  logistics_company_id?: number;
  ship_address_id: number;
  auto_fetch: boolean;
}

export interface BatchShipResultItem {
  order_id: number;
  order_no?: string | null;
  success: boolean;
  logistics_company_id?: number | null;
  tracking_number?: string | null;
  detail: string;
}

export interface BatchShipResult {
  success_count: number;
  failure_count: number;
  items: BatchShipResultItem[];
}

export interface BatchShipImportPreviewItem {
  row_no: number;
  order_id?: number | null;
  order_no?: string | null;
  customer_name?: string | null;
  order_status?: string | null;
  payment_status?: string | null;
  shipping_status?: string | null;
  tracking_number?: string | null;
  logistics_company_note?: string | null;
  matched: boolean;
  shippable: boolean;
  detail: string;
}

export interface BatchShipImportPreviewResult {
  total_rows: number;
  matched_count: number;
  shippable_count: number;
  failed_count: number;
  items: BatchShipImportPreviewItem[];
}

export interface RefundOrderPayload {
  reason?: string;
  amount?: number;
}

export interface Customer {
  id: number;
  name: string;
  email?: string | null;
  phone?: string | null;
  tags?: string[] | null;
  points: number;
  avatar_url?: string | null;
  member_level_id?: number | null;
  member_level?: { id: number; name: string; code: string; icon?: string | null } | null;
}

export interface TagLibrary {
  id: number;
  name: string;
  color: string;
  description?: string | null;
  created_at: string;
  updated_at: string;
}

export interface TagLibraryPayload {
  name: string;
  color: string;
  description?: string;
}

export interface AnnouncementLink {
  type: 'page' | 'url' | 'phone' | 'miniProgram';
  value: string;
}

export interface Announcement {
  id: number;
  content: string;
  link?: AnnouncementLink | null;
  sort_order: number;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface AnnouncementReferencePage {
  page_id: number;
  page_name: string;
  slug: string;
  status: string;
  sources: string[];
}

export interface AnnouncementReferenceResponse {
  announcement_id: number;
  enabled: boolean;
  can_delete: boolean;
  references: AnnouncementReferencePage[];
}

export interface AnnouncementPayload {
  content: string;
  link?: AnnouncementLink | null;
  sort_order: number;
  enabled: boolean;
}

export interface CartSkuSpec {
  spec_id: number;
  spec_name: string;
  spec_value_id: number;
  spec_value: string;
}

export interface CartItem {
  id: number;
  product_id: number;
  sku_id: number;
  quantity: number;
  product_name: string;
  product_slug: string;
  product_status: string;
  cover_image?: string | null;
  price: number | string;
  market_price?: number | string | null;
  stock: number;
  sku_code: string;
  sku_image?: string | null;
  specs: CartSkuSpec[];
  created_at: string;
  updated_at: string;
}

export interface CartOrderItem extends CartItem {
  unit_price: number | string;
  subtotal: number | string;
}

export interface CartOrderUserSnapshot {
  customer_id: number;
  customer_name: string;
  email?: string | null;
  phone?: string | null;
}

export interface CartOrder {
  customer_id: number;
  status: string;
  created_at: string;
  updated_at: string;
  total_quantity: number;
  total_amount: number | string;
  user: CartOrderUserSnapshot;
  items: CartOrderItem[];
}

export interface CartOrderListQuery {
  customer_id?: number;
  keyword?: string;
  start_time?: string;
  end_time?: string;
  page?: number;
  page_size?: number;
}

export interface CartOrderBatchCheckoutItem {
  customer_id: number;
  address_id?: number | null;
  user_coupon_id?: number | null;
  remark?: string | null;
}

export interface CartOrderBatchCheckoutResponse {
  detail: string;
  items: Array<{
    customer_id: number;
    order_id: number;
    order_no: string;
    payable_amount: number | string;
  }>;
}

export interface FavoriteItem {
  id: number;
  customer_id: number;
  product_id: number;
  sku_id: number;
  product_name: string;
  product_slug: string;
  product_status: string;
  cover_image?: string | null;
  price: number | string;
  market_price?: number | string | null;
  stock: number;
  sku_code: string;
  sku_image?: string | null;
  specs: CartSkuSpec[];
  created_at: string;
  updated_at: string;
}

export interface FavoriteBatchMoveResponse {
  detail: string;
  items: Array<{
    customer_id: number;
    moved_count: number;
    skipped_existing_count: number;
  }>;
}

export interface LogisticsCompany {
  id: number;
  name: string;
  code: string;
  phone?: string | null;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface LogisticsCompanyOption {
  id: number;
  name: string;
  code: string;
  enabled: boolean;
}

export interface LogisticsCompanyPayload {
  name: string;
  code: string;
  phone?: string;
  enabled: boolean;
}

export type LogisticsApiProvider = 'kdniao' | 'cainiao' | 'mock';

export interface LogisticsApiConfig {
  id?: number;
  provider: LogisticsApiProvider;
  merchant_id?: string | null;
  api_key?: string | null;
  api_secret?: string | null;
  callback_url?: string | null;
  enabled: boolean;
  extra_config?: Record<string, unknown> | null;
  updated_by?: number | null;
  created_at?: string;
  updated_at?: string;
}

export interface ShipAddress {
  id: number;
  contact: string;
  phone: string;
  province_code?: string | null;
  city_code?: string | null;
  district_code?: string | null;
  province?: string | null;
  city?: string | null;
  district?: string | null;
  detail: string;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export interface ShipAddressOption {
  id: number;
  contact: string;
  phone: string;
  province_code?: string | null;
  city_code?: string | null;
  district_code?: string | null;
  province?: string | null;
  city?: string | null;
  district?: string | null;
  detail: string;
  is_default: boolean;
}

export interface ShipAddressPayload {
  contact: string;
  phone: string;
  province_code: string;
  city_code: string;
  district_code: string;
  province: string;
  city: string;
  district: string;
  detail: string;
  is_default: boolean;
}

export interface RegionNode {
  code: string;
  name: string;
  children?: RegionNode[];
}

export interface FreightRule {
  regions: string[];
  first_piece?: number | string | null;
  first_price?: number | string | null;
  extra_piece?: number | string | null;
  extra_price?: number | string | null;
  free_shipping: boolean;
  condition?: string | null;
}

export interface FreightTemplate {
  id: number;
  name: string;
  billing_type: BillingType;
  rules: FreightRule[];
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export interface FreightTemplatePayload {
  name: string;
  billing_type: BillingType;
  rules: FreightRule[];
  is_default: boolean;
}

export interface FreightCalculatePayload {
  template_id: number;
  region?: {
    province: string;
    city?: string;
    district?: string;
  };
  items?: Array<{
    product_id: number;
    quantity: number;
    weight?: number;
  }>;
  province?: string;
  city?: string;
  district?: string;
  total_piece?: number;
  total_weight?: number;
}

export interface FreightCalculateResult {
  template_id: number;
  billing_type: BillingType;
  freight: number | string;
  amount: number | string;
  matched_regions: string[];
  free_shipping: boolean;
  condition?: string | null;
}

export interface WaybillPrintPayload {
  order_ids: number[];
  paper_size?: string;
}

export interface WaybillPrintResult {
  order_ids: number[];
  printed_count: number;
  html: string;
}

export interface CustomerPayload {
  name: string;
  email?: string;
  phone?: string;
  tags: string[];
  avatar_url?: string;
  member_level_id?: number | null;
}

export interface MemberLevel {
  id: number;
  name: string;
  code: string;
  icon?: string | null;
  min_points: number;
  sort_order: number;
  is_default: boolean;
  enabled: boolean;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface MemberLevelPayload {
  name: string;
  code: string;
  icon?: string;
  min_points: number;
  sort_order: number;
  is_default: boolean;
  enabled: boolean;
}

export type PointsRecordType = 'earn' | 'spend' | 'adjust';

export interface PointsRecord {
  id: number;
  customer_id: number;
  type: PointsRecordType;
  points_change: number;
  balance_after: number;
  description?: string | null;
  source: string;
  created_at: string;
}

export interface PointsAdjustPayload {
  points_change: number;
  description: string;
}

export interface PointsAdjustResponse {
  customer_id: number;
  points: number;
  detail: string;
}

export interface PointsRule {
  id: number;
  rule_key: string;
  rule_value: string;
  description?: string | null;
  enabled: boolean;
  updated_at: string;
}

export interface PointsRuleUpdateItem {
  rule_key: string;
  rule_value: string;
  description?: string;
  enabled: boolean;
}

export interface PointsRuleListResponse {
  items: PointsRule[];
}

export interface OrderFulfillmentSetting {
  rule_key: string;
  rule_value: string;
  description?: string | null;
  enabled: boolean;
}

export interface OrderFulfillmentSettingsResponse {
  items: OrderFulfillmentSetting[];
}

export interface PointsExchangeSettings {
  enabled: boolean;
  rules_text?: string | null;
  updated_at?: string | null;
}

export interface PointsExchangeUserDistributionBucket {
  label: string;
  min_points: number;
  max_points?: number | null;
  user_count: number;
  percentage: number;
}

export interface PointsExchangeProductStatistic {
  product_id: number;
  product_name: string;
  exchange_points_total: number;
  order_count: number;
  quantity: number;
  payable_amount: number | string;
}

export interface PointsExchangeDashboard {
  issued_points_total: number;
  exchanged_points_total: number;
  exchange_order_count: number;
  exchange_success_count: number;
  exchange_conversion_rate: number;
  user_distribution: PointsExchangeUserDistributionBucket[];
  top_products: PointsExchangeProductStatistic[];
}

export interface Promotion {
  id: number;
  name: string;
  code: string;
  description?: string | null;
  discount_type: 'fixed' | 'percentage';
  discount_value: number | string;
  is_active: boolean;
}

export interface PromotionPayload {
  name: string;
  code: string;
  description?: string;
  discount_type: 'fixed' | 'percentage';
  discount_value: number;
  is_active: boolean;
}

export type CouponTemplateType = 'discount' | 'rate' | 'fixed';
export type CouponGoodsScope = 'all' | 'category' | 'products';
export type SeckillStatus = 'upcoming' | 'ongoing' | 'ended';

export interface CouponTemplate {
  id: number;
  name: string;
  type: CouponTemplateType;
  value: number | string;
  min_order_amount: number | string;
  valid_days: number;
  total_quantity: number;
  issued_quantity: number;
  used_quantity: number;
  per_user_limit: number;
  goods_scope: CouponGoodsScope;
  scope_detail?: { ids?: number[] } | null;
  description?: string | null;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface CouponTemplatePayload {
  name: string;
  type: CouponTemplateType;
  value: number;
  min_order_amount: number;
  valid_days: number;
  total_quantity: number;
  per_user_limit: number;
  goods_scope: CouponGoodsScope;
  scope_detail?: { ids?: number[] } | null;
  description?: string;
  enabled: boolean;
}

export interface CouponIssuePayload {
  customer_ids?: number[];
  quantity_per_user: number;
  issue_count?: number;
}

export interface CouponIssueResult {
  detail: string;
  template_id: number;
  issued_increment: number;
  issued_quantity: number;
}

export interface CouponTemplateClaimRecord {
  id: number;
  template_id: number;
  customer_id: number;
  customer_name: string;
  customer_account?: string | null;
  status: 'available' | 'used' | 'expired';
  valid_from: string;
  expires_at: string;
  used_at?: string | null;
  created_at: string;
  updated_at: string;
  order_id?: number | null;
  order_no?: string | null;
}

export interface Seckill {
  id: number;
  product_id: number;
  sku_id: number;
  product_name: string;
  product_price: number | string;
  sku_code: string;
  sku_image?: string | null;
  sku_specs?: Array<{ spec_id: number; spec_name: string; spec_value_id: number; spec_value: string }> | null;
  seckill_price: number | string;
  stock: number;
  sold: number;
  available_stock: number;
  limit_per_user: number;
  start_time: string;
  end_time: string;
  status: SeckillStatus;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface SeckillPayload {
  product_id: number;
  sku_id: number;
  seckill_price: number;
  stock: number;
  limit_per_user: number;
  start_time: string;
  end_time: string;
  enabled: boolean;
}

export interface PaymentConfig {
  id: number;
  channel: PaymentChannel;
  merchant_name: string;
  merchant_id: string;
  app_id?: string | null;
  callback_url?: string | null;
  is_sandbox: boolean;
  is_active: boolean;
  extra_config?: Record<string, unknown> | null;
}

export interface PaymentConfigPayload {
  channel: PaymentChannel;
  merchant_name: string;
  merchant_id: string;
  app_id?: string;
  api_key?: string;
  private_key?: string;
  public_key?: string;
  callback_url?: string;
  is_sandbox: boolean;
  is_active: boolean;
  extra_config?: Record<string, unknown> | null;
}

export interface PaymentCredentialUploadReservationPayload {
  field_name: string;
  file_name: string;
}

export interface PaymentCredentialUploadReservationResponse {
  config_id: number;
  field_name: string;
  file_name: string;
  object_key: string;
  object_uri: string;
  upload_token: string;
  upload_method: string;
  upload_url: string;
  expires_in_seconds: number;
  detail: string;
}

export interface PaymentCredentialBindUploadPayload {
  field_name: string;
  upload_token: string;
}

export interface PaymentCredentialBindUploadResponse {
  config_id: number;
  updated_field: string;
  storage_mode: string;
  object_key: string;
  object_uri: string;
  detail: string;
}

export interface PaymentCredentialAssetVersion {
  version: number;
  object_key: string;
  object_uri: string;
  file_name?: string | null;
  is_active: boolean;
}

export interface PaymentCredentialAssetEntry {
  field_name: string;
  current_object_key?: string | null;
  current_object_uri?: string | null;
  file_name?: string | null;
  versions: PaymentCredentialAssetVersion[];
}

export interface PaymentCredentialAssetListResponse {
  config_id: number;
  assets: PaymentCredentialAssetEntry[];
}

export interface PaymentCredentialDeleteResponse {
  config_id: number;
  updated_field: string;
  deleted_object_uri?: string | null;
  deleted_file: boolean;
  detail: string;
}

export interface BackendPageNode {
  id: string;
  type: ComponentType;
  props: Record<string, unknown>;
  style: Record<string, string | number>;
  layout: Record<string, unknown>;
  children: BackendPageNode[];
}

export type PageSchema = BackendPageNode;

export interface NavigationLink {
  type: 'page' | 'url' | 'phone' | 'miniProgram';
  value: string;
}

export interface NavigationTab {
  label: string;
  icon: string;
  link: NavigationLink;
}

export interface PageNavigationConfig {
  tabs: NavigationTab[];
  activeColor: string;
  inactiveColor: string;
  defaultActive: number;
  backgroundColor: string;
}

export interface PageEntity {
  id: number;
  name: string;
  slug: string;
  terminal_type: TerminalType;
  status: string;
  version: number;
  page_schema: PageSchema;
  navigation?: PageNavigationConfig | null;
  published_slug?: string | null;
  published_navigation?: PageNavigationConfig | null;
  published_schema?: PageSchema | null;
  published_at?: string | null;
  created_by?: number | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface PagePayload {
  name: string;
  slug: string;
  terminal_type: TerminalType;
  page_schema: PageSchema;
  navigation?: PageNavigationConfig | null;
}

export interface PublishedPageResponse {
  source: string;
  id: number;
  slug: string;
  terminal_type: TerminalType;
  schema: PageSchema;
  navigation?: PageNavigationConfig | null;
  version: number;
  published_at?: string | null;
}

export interface PagePreviewSettings {
  h5_base_url?: string | null;
  preview_token_ttl_seconds: number;
}

export interface PagePreviewSession {
  preview_token: string;
  expires_at: string;
  preview_path: string;
  preview_url?: string | null;
  page_id: number;
  slug: string;
}

export interface SiteRouteBinding {
  key: string;
  path: string;
  slug: string;
  title: string;
  enabled: boolean;
}

export interface SiteThemeConfig {
  primaryColor: string;
  accentColor: string;
  pageBackground: string;
  cardBackground: string;
  textColor: string;
  mutedTextColor: string;
}

export interface SiteAppShellConfig {
  showHeader: boolean;
  headerTitle: string;
  headerBackground: string;
  headerTextColor: string;
  showGlobalCustomerService: boolean;
}

export interface SiteLegalDocumentItem {
  title: string;
  content: string;
}

export interface SiteLegalDocuments {
  userAgreement: SiteLegalDocumentItem;
  privacyPolicy: SiteLegalDocumentItem;
  platformServiceTerms: SiteLegalDocumentItem;
}

export interface SiteSettings {
  theme: SiteThemeConfig;
  app_shell: SiteAppShellConfig;
  default_navigation: PageNavigationConfig;
  route_bindings: SiteRouteBinding[];
  legal_documents: SiteLegalDocuments;
  updated_at?: string | null;
}

export interface ClientExportConfig {
  api_base_url: string;
  template_dir: string;
}

export interface ClientExportPayload {
  slugs: string[];
}

export interface PageTemplateEntity {
  id: number;
  name: string;
  description?: string | null;
  source_page_id?: number | null;
  page_schema: PageSchema;
  template_schema: PageSchema;
  template_navigation?: PageNavigationConfig | null;
  preview_image?: string | null;
  category?: string | null;
  variant?: string | null;
  is_system?: boolean;
  created_by?: number | null;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface SaveTemplatePayload {
  name: string;
  description?: string;
  source_page_id?: number;
  page_schema?: PageSchema;
  template_navigation?: PageNavigationConfig | null;
  preview_image?: string;
  category?: string;
  variant?: string;
  is_system?: boolean;
}

export interface UpdateTemplatePayload {
  name?: string;
  description?: string;
  page_schema?: PageSchema;
  template_navigation?: PageNavigationConfig | null;
  preview_image?: string;
  category?: string;
  variant?: string;
  is_system?: boolean;
}

export interface InstantiateTemplatePayload {
  name?: string;
  slug?: string;
  terminal_type: TerminalType;
}

export interface PageFromTemplatePayload {
  template_id: number;
  page_name: string;
  slug: string;
  terminal_type: TerminalType;
}

export interface PuckContentItem {
  type: Exclude<ComponentType, 'Page'>;
  props: Record<string, unknown> & { id?: string };
}

export interface PuckPageData {
  root: {
    props?: Record<string, unknown>;
  };
  content: PuckContentItem[];
  zones?: Record<string, PuckContentItem[]>;
}

export interface CustomerServiceConversation {
  id: number;
  customer_id?: number | null;
  visitor_identifier: string;
  customer_name: string;
  customer_avatar_url?: string | null;
  status: 'active' | 'closed';
  created_at: string;
  updated_at: string;
  last_message_at?: string | null;
  unread_count: number;
  assigned_to?: number | null;
  assigned_to_name?: string | null;
  assigned_to_avatar_url?: string | null;
  last_message_preview?: string | null;
}

export interface CustomerServiceMessage {
  id: number;
  conversation_id: number;
  sender_type: 'customer' | 'staff';
  sender_id?: number | null;
  sender_name: string;
  sender_avatar_url?: string | null;
  content: string;
  message_type: 'text' | 'image';
  created_at: string;
  is_read: boolean;
}

export interface CustomerServiceSettings {
  id: number;
  working_hours: string;
  welcome_message: string;
  offline_message?: string | null;
  updated_at: string;
  updated_by?: number | null;
}

export interface CustomerServiceConversationPayload {
  visitor_identifier?: string;
  customer_id?: number | null;
}

export interface CustomerServiceMessagePayload {
  content: string;
  message_type?: 'text' | 'image';
  client_message_id?: string;
}

export interface CustomerServiceAssignPayload {
  assigned_to: number | null;
}

export interface CustomerServiceSettingsPayload {
  working_hours: string;
  welcome_message: string;
  offline_message?: string | null;
}

export interface CustomerServiceStaffProfile {
  user_id: number;
  username: string;
  avatar_url?: string | null;
}

export interface CustomerServiceAvailability {
  online: boolean;
  active_staff_count: number;
  working_hours: string;
  message: string;
}

export interface CustomerServiceUnreadSummary {
  total_unread: number;
  unread_conversation_count: number;
  by_conversation: Record<string, number>;
  updated_at: string;
}

const ACCESS_TOKEN_KEY = 'admin_access_token';
const REFRESH_TOKEN_KEY = 'admin_refresh_token';
const USER_KEY = 'admin_user_profile';

export const authStorage = {
  getAccessToken: () => localStorage.getItem(ACCESS_TOKEN_KEY),
  getRefreshToken: () => localStorage.getItem(REFRESH_TOKEN_KEY),
  getUser: (): UserProfile | null => {
    const raw = localStorage.getItem(USER_KEY);
    if (!raw) {
      return null;
    }
    try {
      return JSON.parse(raw) as UserProfile;
    } catch {
      return null;
    }
  },
  setAuth: (token: TokenResponse, user?: UserProfile | null) => {
    localStorage.setItem(ACCESS_TOKEN_KEY, token.access_token);
    localStorage.setItem(REFRESH_TOKEN_KEY, token.refresh_token);
    if (user) {
      localStorage.setItem(USER_KEY, JSON.stringify(user));
    }
  },
  setUser: (user: UserProfile | null) => {
    if (user) {
      localStorage.setItem(USER_KEY, JSON.stringify(user));
    } else {
      localStorage.removeItem(USER_KEY);
    }
  },
  clear: () => {
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },
};

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  user: UserProfile | null;
  setAuth: (token: TokenResponse, user?: UserProfile | null) => void;
  setUser: (user: UserProfile | null) => void;
  clearAuth: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: authStorage.getAccessToken(),
  refreshToken: authStorage.getRefreshToken(),
  user: authStorage.getUser(),
  setAuth: (token, user) => {
    authStorage.setAuth(token, user ?? undefined);
    set({
      accessToken: token.access_token,
      refreshToken: token.refresh_token,
      user: user ?? authStorage.getUser(),
    });
  },
  setUser: (user) => {
    authStorage.setUser(user);
    set({ user });
  },
  clearAuth: () => {
    authStorage.clear();
    set({ accessToken: null, refreshToken: null, user: null });
  },
}));

export function hasAdminAccess(user: UserProfile | null) {
  if (!user) {
    return false;
  }
  return user.is_superuser || user.roles.some((role) => role.code === 'admin');
}

export function hasSuperuserAccess(user: UserProfile | null) {
  return Boolean(user?.is_superuser);
}

export function hasPermission(user: UserProfile | null, permissionCode: string) {
  if (!user) {
    return false;
  }
  if (user.is_superuser) {
    return true;
  }
  return (user.permissions || []).some((permission) => permission.code === permissionCode);
}

function extractErrorMessage(error: unknown) {
  if (!axios.isAxiosError(error)) {
    return '请求失败，请稍后重试';
  }

  const detail = error.response?.data?.detail;
  if (typeof detail === 'string') {
    return detail;
  }

  if (Array.isArray(detail)) {
    return detail
      .map((item) => (typeof item?.msg === 'string' ? item.msg : null))
      .filter(Boolean)
      .join('；');
  }

  return error.message || '请求失败，请稍后重试';
}

export const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 20000,
});

http.interceptors.request.use((config) => {
  const token = authStorage.getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

http.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      authStorage.clear();
      if (!window.location.pathname.startsWith('/login')) {
        appMessage.warning('登录已失效，请重新登录');
        window.location.href = '/login';
      }
      return Promise.reject(error);
    }

    const skipGlobalError =
      error.config?.headers?.['X-Skip-Global-Error'] === '1' || error.config?.headers?.['x-skip-global-error'] === '1';
    if (skipGlobalError) {
      return Promise.reject(error);
    }

    appMessage.error(extractErrorMessage(error));
    return Promise.reject(error);
  },
);

export function formatCurrency(value: number | string | undefined | null) {
  const numericValue = Number(value ?? 0);
  return new Intl.NumberFormat('zh-CN', {
    style: 'currency',
    currency: 'CNY',
    maximumFractionDigits: 2,
  }).format(Number.isNaN(numericValue) ? 0 : numericValue);
}

export function slugify(value: string) {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9\u4e00-\u9fa5]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

export function safeJsonParse<T>(value: string, fallback: T): T {
  try {
    return JSON.parse(value) as T;
  } catch {
    return fallback;
  }
}

export function buildIdempotencyHeaders(seed?: string) {
  const suffix = Math.random().toString(36).slice(2, 10);
  return { 'X-Idempotency-Key': `${seed || 'req'}-${Date.now()}-${suffix}` };
}

export function buildWebSocketUrl(path: string, params?: Record<string, string | number | null | undefined>) {
  const baseUrl = import.meta.env.VITE_API_BASE_URL || window.location.origin;
  const normalizedBase = baseUrl.startsWith('http') ? baseUrl : window.location.origin;
  const url = new URL(path, normalizedBase);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') {
        url.searchParams.set(key, String(value));
      }
    });
  }
  return url.toString();
}

export function normalizeAssetUrl(url?: string | null) {
  if (!url) {
    return url ?? null;
  }
  try {
    const parsed = new URL(url, window.location.origin);
    if (parsed.pathname.startsWith('/uploads/')) {
      return `${parsed.pathname}${parsed.search}${parsed.hash}`;
    }
    return url;
  } catch {
    return url;
  }
}

function normalizeCustomerServiceConversation(conversation: CustomerServiceConversation): CustomerServiceConversation {
  return {
    ...conversation,
    customer_avatar_url: normalizeAssetUrl(conversation.customer_avatar_url),
    assigned_to_avatar_url: normalizeAssetUrl(conversation.assigned_to_avatar_url),
  };
}

function normalizeCustomerServiceMessage(message: CustomerServiceMessage): CustomerServiceMessage {
  return {
    ...message,
    sender_avatar_url: normalizeAssetUrl(message.sender_avatar_url),
  };
}

function normalizeCustomerServiceStaffProfile(profile: CustomerServiceStaffProfile): CustomerServiceStaffProfile {
  return {
    ...profile,
    avatar_url: normalizeAssetUrl(profile.avatar_url),
  };
}

function normalizeProduct(product: Product): Product {
  return {
    ...product,
    cover_image: normalizeAssetUrl(product.cover_image),
    images: product.images?.map((item) => normalizeAssetUrl(item) || '').filter(Boolean) || product.images,
  };
}

function normalizeProductDetail(product: ProductDetail): ProductDetail {
  return {
    ...normalizeProduct(product),
    specs: product.specs,
    skus: product.skus.map((sku) => ({
      ...sku,
      image: normalizeAssetUrl(sku.image),
    })),
  };
}

export const authApi = {
  login: async (payload: LoginPayload) => {
    const { data } = await http.post<TokenResponse>('/auth/login', payload);
    return data;
  },
  me: async () => {
    const { data } = await http.get<UserProfile>('/auth/me');
    return data;
  },
  changePassword: async (payload: ChangePasswordPayload) => {
    const { data } = await http.post<UserProfile>('/users/change-password', payload);
    return data;
  },
};

export const adminUsersApi = {
  list: async (params?: { keyword?: string; status?: string; role_id?: number; page?: number; page_size?: number }) => {
    const { data } = await http.get<UsersListResponse>('/users', { params });
    return data;
  },
  checkUsername: async (username: string, exclude_user_id?: number) => {
    const { data } = await http.get<UsernameAvailabilityResponse>('/users/check-username', {
      params: { username, exclude_user_id },
      headers: { 'X-Skip-Global-Error': '1' },
    });
    return data;
  },
  updateUsername: async (userId: number, payload: UpdateUsernamePayload) => {
    const { data } = await http.patch<UserProfile>(`/users/${userId}/username`, payload);
    return data;
  },
  replaceRoles: async (userId: number, roleIds: number[]) => {
    const { data } = await http.post<UserProfile>(`/users/${userId}/roles`, { role_ids: roleIds });
    return data;
  },
  batchManageRoles: async (payload: BatchUserRolesPayload) => {
    const { data } = await http.post<{ updated_user_ids: number[]; action: string; affected_count: number }>('/users/roles/batch', payload);
    return data;
  },
  forcePasswordExpire: async (userId: number, reason?: string) => {
    const { data } = await http.post<UserProfile>(`/users/${userId}/force-password-expire`, { reason });
    return data;
  },
};

export const rolesApi = {
  list: async () => {
    const { data } = await http.get<RoleDetail[]>('/roles');
    return data;
  },
  create: async (payload: RolePayload) => {
    const { data } = await http.post<RoleDetail>('/roles', payload);
    return data;
  },
  update: async (roleId: number, payload: RolePayload) => {
    const { data } = await http.patch<RoleDetail>(`/roles/${roleId}`, payload);
    return data;
  },
  remove: async (roleId: number) => {
    await http.delete(`/roles/${roleId}`);
  },
  assignPermissions: async (roleId: number, permissionCodes: string[], reason?: string) => {
    const { data } = await http.post<RoleDetail>(`/roles/${roleId}/permissions`, {
      permission_codes: permissionCodes,
      reason,
    });
    return data;
  },
};

export const permissionsApi = {
  list: async (params?: { resource_type?: string; module?: string }) => {
    const { data } = await http.get<Permission[]>('/permissions', { params });
    return data;
  },
};

export const auditLogsApi = {
  list: async (params?: { target_type?: string; action?: string; keyword?: string; limit?: number }) => {
    const { data } = await http.get<AuditLogEntry[]>('/audit-logs', { params });
    return data;
  },
};

export const productsApi = {
  listCategories: async () => {
    const { data } = await http.get<ProductCategory[]>('/product-categories');
    return data;
  },
  listCategoryTree: async () => {
    const { data } = await http.get<ProductCategory[]>('/product-categories/tree');
    return data;
  },
  getCategory: async (categoryId: number) => {
    const { data } = await http.get<ProductCategory>(`/product-categories/${categoryId}`);
    return data;
  },
  createCategory: async (payload: ProductCategoryPayload) => {
    const { data } = await http.post<ProductCategory>('/product-categories', payload);
    return data;
  },
  updateCategory: async (categoryId: number, payload: Partial<ProductCategoryPayload>) => {
    const { data } = await http.put<ProductCategory>(`/product-categories/${categoryId}`, payload);
    return data;
  },
  deleteCategory: async (categoryId: number) => {
    await http.delete(`/product-categories/${categoryId}`);
  },
  listStoreCategories: async () => {
    const { data } = await http.get<ProductCategory[]>('/categories');
    return data;
  },
  listStoreCategoryTree: async () => {
    const { data } = await http.get<ProductCategory[]>('/categories/tree');
    return data;
  },
  listProducts: async (params: ProductQuery) => {
    const { data } = await http.get<PaginatedResponse<Product>>('/products', { params });
    return {
      ...data,
      items: data.items.map(normalizeProduct),
    };
  },
  getProduct: async (productId: number) => {
    const { data } = await http.get<ProductDetail>(`/products/${productId}`);
    return normalizeProductDetail(data);
  },
  createProduct: async (payload: ProductPayload) => {
    const { data } = await http.post<ProductDetail>('/products', payload);
    return normalizeProductDetail(data);
  },
  updateProduct: async (productId: number, payload: Partial<ProductPayload>) => {
    const { data } = await http.patch<ProductDetail>(`/products/${productId}`, payload);
    return normalizeProductDetail(data);
  },
  deleteProduct: async (productId: number) => {
    const { data } = await http.delete<Product>(`/products/${productId}`);
    return data;
  },
  reserveImageUpload: async () => {
    const { data } = await http.post<UploadPlaceholderResponse>('/products/uploads/product-image');
    return data;
  },
  uploadToObjectStorage: async (uploadUrl: string, file: File) => {
    const response = await fetch(uploadUrl, {
      method: 'PUT',
      body: file,
      headers: {
        'Content-Type': file.type || 'application/octet-stream',
      },
    });

    if (!response.ok) {
      throw new Error('图片上传失败');
    }
  },
};

export const ordersApi = {
  listOrders: async (params?: OrderListQuery) => {
    const { data } = await http.get<PaginatedResponse<Order>>('/orders', { params });
    return data;
  },
  getOrder: async (orderId: number) => {
    const { data } = await http.get<Order>(`/orders/${orderId}`);
    return data;
  },
  shipOrder: async (orderId: number, payload: ShipOrderPayload) => {
    const { data } = await http.post<Order>(`/orders/${orderId}/ship`, payload);
    return data;
  },
  batchShip: async (payload: BatchShipPayload) => {
    const { data } = await http.post<BatchShipResult>('/orders/batch-ship', payload);
    return data;
  },
  previewBatchShipImport: async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    const { data } = await http.post<BatchShipImportPreviewResult>('/orders/batch-ship/import-preview', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },
  refundOrder: async (orderId: number, payload: RefundOrderPayload) => {
    const { data } = await http.post<Order>(`/orders/${orderId}/refund`, payload);
    return data;
  },
  closeOrder: async (orderId: number) => {
    const { data } = await http.post<Order>(`/orders/${orderId}/close`);
    return data;
  },
  updateExchangeOrderDetail: async (
    orderId: number,
    payload: Partial<Pick<Order, 'remark' | 'delivery_contact' | 'delivery_phone' | 'delivery_province' | 'delivery_city' | 'delivery_district' | 'delivery_detail'>>,
  ) => {
    const { data } = await http.put<Order>(`/orders/${orderId}/exchange-detail`, payload);
    return data;
  },
  updateExchangeOrderStatus: async (orderId: number, status: 'pending' | 'paid' | 'shipped' | 'completed' | 'closed') => {
    const { data } = await http.post<Order>(`/orders/${orderId}/exchange-status`, { status });
    return data;
  },
};

export const afterSalesAdminApi = {
  meta: async () => {
    const { data } = await http.get<{ reason_options: string[]; warehouses: ReturnWarehouse[]; after_sale_types: AfterSaleTypeConfig[] }>('/admin/after-sales/meta');
    return data;
  },
  dashboard: async (params?: { start_time?: string; end_time?: string; status?: AfterSaleStatus; type?: AfterSaleType; handler_id?: number }) => {
    const { data } = await http.get<AfterSaleDashboard>('/admin/after-sales/dashboard', { params });
    return data;
  },
  list: async (params: { page?: number; page_size?: number; keyword?: string; status?: AfterSaleStatus; type?: AfterSaleType; handler_id?: number; start_time?: string; end_time?: string }) => {
    const { data } = await http.get<PaginatedResponse<AfterSaleListItem>>('/admin/after-sales', { params });
    return data;
  },
  get: async (afterSaleId: number) => {
    const { data } = await http.get<AfterSaleDetail>(`/admin/after-sales/${afterSaleId}`);
    return data;
  },
  audit: async (afterSaleId: number, payload: AfterSaleAuditPayload) => {
    const { data } = await http.put<AfterSaleDetail>(`/admin/after-sales/${afterSaleId}/audit`, payload, { headers: buildIdempotencyHeaders(`after-sale-audit-${afterSaleId}`) });
    return data;
  },
  close: async (afterSaleId: number, reason?: string) => {
    const { data } = await http.put<AfterSaleDetail>(`/admin/after-sales/${afterSaleId}/close`, { reason }, { headers: buildIdempotencyHeaders(`after-sale-close-${afterSaleId}`) });
    return data;
  },
  batchAudit: async (items: Array<AfterSaleAuditPayload & { after_sale_id: number }>) => {
    const { data } = await http.post<{ processed_ids: number[]; count: number }>('/admin/after-sales/batch-audit', { items }, { headers: buildIdempotencyHeaders('after-sale-batch-audit') });
    return data;
  },
  refund: async (afterSaleId: number, payload: AfterSaleRefundPayload) => {
    const { data } = await http.post<AfterSaleDetail>(`/admin/after-sales/${afterSaleId}/refund`, payload, { headers: buildIdempotencyHeaders(`after-sale-refund-${afterSaleId}`) });
    return data;
  },
  reship: async (afterSaleId: number, payload: AfterSaleReshipPayload) => {
    const { data } = await http.post<AfterSaleDetail>(`/admin/after-sales/${afterSaleId}/reship`, payload, { headers: buildIdempotencyHeaders(`after-sale-reship-${afterSaleId}`) });
    return data;
  },
  listTypeConfigs: async () => {
    const { data } = await http.get<AfterSaleTypeConfig[]>('/admin/after-sales/type-configs');
    return data;
  },
  createTypeConfig: async (payload: Omit<AfterSaleTypeConfig, 'id' | 'created_at' | 'updated_at'>) => {
    const { data } = await http.post<AfterSaleTypeConfig>('/admin/after-sales/type-configs', payload, { headers: buildIdempotencyHeaders('after-sale-type-config-create') });
    return data;
  },
  updateTypeConfig: async (configId: number, payload: Partial<Omit<AfterSaleTypeConfig, 'id' | 'created_at' | 'updated_at' | 'code'>>) => {
    const { data } = await http.put<AfterSaleTypeConfig>(`/admin/after-sales/type-configs/${configId}`, payload, { headers: buildIdempotencyHeaders(`after-sale-type-config-${configId}`) });
    return data;
  },
  qualityInspect: async (afterSaleId: number, payload: AfterSaleQualityInspectPayload) => {
    const { data } = await http.post<AfterSaleDetail>(`/admin/after-sales/${afterSaleId}/quality-inspection`, payload, { headers: buildIdempotencyHeaders(`after-sale-quality-${afterSaleId}`) });
    return data;
  },
  listTransactionTraces: async (afterSaleId: number) => {
    const { data } = await http.get<AfterSaleTransactionTrace[]>(`/admin/after-sales/${afterSaleId}/transaction-traces`);
    return data;
  },
  listAllTransactionTraces: async (params: AfterSaleTransactionTraceQuery) => {
    const { data } = await http.get<PaginatedResponse<AfterSaleTransactionTrace>>('/admin/after-sales/transaction-traces', { params });
    return data;
  },
  exportCsv: async (params: { keyword?: string; status?: AfterSaleStatus; type?: AfterSaleType; handler_id?: number; start_time?: string; end_time?: string }) => {
    const response = await http.get('/admin/after-sales', { params: { ...params, export_csv: true }, responseType: 'blob' });
    return response.data as Blob;
  },
};

export const logisticsApi = {
  listCompanies: async (params: { keyword?: string; enabled?: boolean; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<LogisticsCompany>>('/logistics/companies', { params });
    return data;
  },
  listEnabledCompanies: async () => {
    const { data } = await http.get<LogisticsCompanyOption[]>('/logistics/companies/options');
    return data;
  },
  createCompany: async (payload: LogisticsCompanyPayload) => {
    const { data } = await http.post<LogisticsCompany>('/logistics/companies', payload);
    return data;
  },
  getApiConfig: async (provider?: LogisticsApiProvider) => {
    const { data } = await http.get<LogisticsApiConfig | null>('/settings/logistics-api', { params: provider ? { provider } : undefined });
    return data;
  },
  updateApiConfig: async (payload: LogisticsApiConfig) => {
    const { data } = await http.put<LogisticsApiConfig>('/settings/logistics-api', payload);
    return data;
  },
  updateCompany: async (companyId: number, payload: Partial<LogisticsCompanyPayload>) => {
    const { data } = await http.put<LogisticsCompany>(`/logistics/companies/${companyId}`, payload);
    return data;
  },
  deleteCompany: async (companyId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/logistics/companies/${companyId}`);
    return data;
  },
  listShipAddresses: async (params: { keyword?: string; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<ShipAddress>>('/ship-addresses', { params });
    return data;
  },
  listRegions: async () => {
    const { data } = await http.get<RegionNode[]>('/regions');
    return data;
  },
  listShipAddressOptions: async () => {
    const { data } = await http.get<ShipAddressOption[]>('/ship-addresses/options');
    return data;
  },
  createShipAddress: async (payload: ShipAddressPayload) => {
    const { data } = await http.post<ShipAddress>('/ship-addresses', payload);
    return data;
  },
  updateShipAddress: async (addressId: number, payload: Partial<ShipAddressPayload>) => {
    const { data } = await http.put<ShipAddress>(`/ship-addresses/${addressId}`, payload);
    return data;
  },
  setDefaultShipAddress: async (addressId: number) => {
    const { data } = await http.post<ShipAddress>(`/ship-addresses/${addressId}/set-default`);
    return data;
  },
  deleteShipAddress: async (addressId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/ship-addresses/${addressId}`);
    return data;
  },
  listFreightTemplates: async (params: { keyword?: string; billing_type?: BillingType; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<FreightTemplate>>('/freight-templates', { params });
    return data;
  },
  createFreightTemplate: async (payload: FreightTemplatePayload) => {
    const { data } = await http.post<FreightTemplate>('/freight-templates', payload);
    return data;
  },
  updateFreightTemplate: async (templateId: number, payload: Partial<FreightTemplatePayload>) => {
    const { data } = await http.put<FreightTemplate>(`/freight-templates/${templateId}`, payload);
    return data;
  },
  deleteFreightTemplate: async (templateId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/freight-templates/${templateId}`);
    return data;
  },
  calculateFreight: async (payload: FreightCalculatePayload) => {
    const { data } = await http.post<FreightCalculateResult>('/freight/calculate', payload);
    return data;
  },
  printWaybill: async (payload: WaybillPrintPayload) => {
    const { data } = await http.post<WaybillPrintResult>('/logistics/print-waybill', payload);
    return data;
  },
};

export const customersApi = {
  listCustomers: async (params: { keyword?: string; tag?: string; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<Customer>>('/customers', { params });
    return data;
  },
  getCustomer: async (customerId: number) => {
    const { data } = await http.get<Customer>(`/customers/${customerId}`);
    return data;
  },
  getCustomerCart: async (customerId: number) => {
    const { data } = await http.get<CartItem[]>(`/customers/${customerId}/cart`);
    return data.map((item) => ({
      ...item,
      cover_image: normalizeAssetUrl(item.cover_image),
      sku_image: normalizeAssetUrl(item.sku_image),
    }));
  },
  getCustomerFavorites: async (customerId: number) => {
    const { data } = await http.get<FavoriteItem[]>(`/customers/${customerId}/favorites`);
    return data.map((item) => ({
      ...item,
      cover_image: normalizeAssetUrl(item.cover_image),
      sku_image: normalizeAssetUrl(item.sku_image),
    }));
  },
  createCustomer: async (payload: CustomerPayload) => {
    const { data } = await http.post<Customer>('/customers', payload);
    return data;
  },
  updateCustomer: async (customerId: number, payload: Partial<CustomerPayload>) => {
    const { data } = await http.patch<Customer>(`/customers/${customerId}`, payload);
    return data;
  },
  deleteCustomer: async (customerId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/customers/${customerId}`);
    return data;
  },
  adjustPoints: async (customerId: number, payload: PointsAdjustPayload) => {
    const { data } = await http.post<PointsAdjustResponse>(`/customers/${customerId}/points/adjust`, payload);
    return data;
  },
  listPointsRecords: async (
    customerId: number,
    params: { page?: number; page_size?: number; type?: PointsRecordType },
  ) => {
    const { data } = await http.get<PaginatedResponse<PointsRecord>>(`/customers/${customerId}/points/records`, { params });
    return data;
  },
};

export const cartOrdersApi = {
  listCartOrders: async (params: CartOrderListQuery) => {
    const { data } = await http.get<PaginatedResponse<CartOrder>>('/cart-orders', { params });
    return {
      ...data,
      items: data.items.map((order) => ({
        ...order,
        items: order.items.map((item) => ({
          ...item,
          cover_image: normalizeAssetUrl(item.cover_image),
          sku_image: normalizeAssetUrl(item.sku_image),
        })),
      })),
    };
  },
  batchDeleteCartOrders: async (customerIds: number[]) => {
    const { data } = await http.post<{ detail: string }>('/cart-orders/batch-delete', { customer_ids: customerIds });
    return data;
  },
  batchCheckoutCartOrders: async (items: CartOrderBatchCheckoutItem[]) => {
    const { data } = await http.post<CartOrderBatchCheckoutResponse>('/cart-orders/batch-checkout', { items });
    return data;
  },
  batchMoveToFavorites: async (customerIds: number[]) => {
    const { data } = await http.post<FavoriteBatchMoveResponse>('/cart-orders/batch-move-to-favorites', { customer_ids: customerIds });
    return data;
  },
};

export const memberLevelsApi = {
  listMemberLevels: async () => {
    const { data } = await http.get<MemberLevel[]>('/member-levels');
    return data;
  },
  createMemberLevel: async (payload: MemberLevelPayload) => {
    const { data } = await http.post<MemberLevel>('/member-levels', payload);
    return data;
  },
  updateMemberLevel: async (memberLevelId: number, payload: Partial<MemberLevelPayload>) => {
    const { data } = await http.patch<MemberLevel>(`/member-levels/${memberLevelId}`, payload);
    return data;
  },
  deleteMemberLevel: async (memberLevelId: number) => {
    await http.delete(`/member-levels/${memberLevelId}`);
  },
};

export const customerServiceApi = {
  listConversations: async (params: {
    keyword?: string;
    status?: string;
    assigned_to?: number;
    page?: number;
    page_size?: number;
    sort_by?: string;
    sort_order?: SortOrder;
  }) => {
    const { data } = await http.get<PaginatedResponse<CustomerServiceConversation>>('/cs/conversations', { params });
    return {
      ...data,
      items: data.items.map(normalizeCustomerServiceConversation),
    };
  },
  createConversation: async (payload: CustomerServiceConversationPayload) => {
    const { data } = await http.post<CustomerServiceConversation>('/cs/conversations', payload);
    return normalizeCustomerServiceConversation(data);
  },
  listMessages: async (conversationId: number, visitorIdentifier?: string) => {
    const { data } = await http.get<CustomerServiceMessage[]>(`/cs/conversations/${conversationId}/messages`, {
      params: visitorIdentifier ? { visitor_identifier: visitorIdentifier } : undefined,
    });
    return data.map(normalizeCustomerServiceMessage);
  },
  createMessage: async (conversationId: number, payload: CustomerServiceMessagePayload, visitorIdentifier?: string) => {
    const { data } = await http.post<CustomerServiceMessage>(`/cs/conversations/${conversationId}/messages`, payload, {
      params: visitorIdentifier ? { visitor_identifier: visitorIdentifier } : undefined,
    });
    return normalizeCustomerServiceMessage(data);
  },
  assignConversation: async (conversationId: number, payload: CustomerServiceAssignPayload) => {
    const { data } = await http.put<CustomerServiceConversation>(`/cs/conversations/${conversationId}/assign`, payload);
    return normalizeCustomerServiceConversation(data);
  },
  closeConversation: async (conversationId: number) => {
    const { data } = await http.put<CustomerServiceConversation>(`/cs/conversations/${conversationId}/close`);
    return normalizeCustomerServiceConversation(data);
  },
  getSettings: async () => {
    const { data } = await http.get<CustomerServiceSettings>('/cs/settings');
    return data;
  },
  getAvailability: async () => {
    const { data } = await http.get<CustomerServiceAvailability>('/cs/availability');
    return data;
  },
  getUnreadSummary: async () => {
    const { data } = await http.get<CustomerServiceUnreadSummary>('/cs/unread-summary');
    return data;
  },
  reportPresence: async () => {
    const { data } = await http.post<CustomerServiceAvailability>('/cs/staff/presence');
    return data;
  },
  updateSettings: async (payload: CustomerServiceSettingsPayload) => {
    const { data } = await http.put<CustomerServiceSettings>('/cs/settings', payload);
    return data;
  },
  getStaffProfile: async () => {
    const { data } = await http.get<CustomerServiceStaffProfile>('/cs/settings/profile');
    return normalizeCustomerServiceStaffProfile(data);
  },
  updateStaffProfile: async (payload: { username: string }) => {
    const { data } = await http.patch<CustomerServiceStaffProfile>('/cs/settings/profile', payload);
    return normalizeCustomerServiceStaffProfile(data);
  },
  uploadStaffAvatar: async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    const { data } = await http.post<CustomerServiceStaffProfile>('/cs/settings/profile/avatar', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return normalizeCustomerServiceStaffProfile(data);
  },
};

function normalizeAdminReview(review: AdminReview): AdminReview {
  return {
    ...review,
    images: review.images.map((item) => normalizeAssetUrl(item) || '').filter(Boolean),
  };
}

function normalizeAdminFeedback(feedback: AdminFeedback): AdminFeedback {
  return {
    ...feedback,
    images: feedback.images.map((item) => normalizeAssetUrl(item) || '').filter(Boolean),
  };
}

function normalizeAdminReviewLike(reviewLike: AdminReviewLike): AdminReviewLike {
  return {
    ...reviewLike,
  };
}

export const reviewsAdminApi = {
  listReviews: async (params: { keyword?: string; status?: ReviewStatus; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<AdminReview>>('/reviews', { params });
    return {
      ...data,
      items: data.items.map(normalizeAdminReview),
    };
  },
  updateReviewStatus: async (reviewId: number, status: ReviewStatus) => {
    const { data } = await http.patch<AdminReview>(`/reviews/${reviewId}`, { status });
    return normalizeAdminReview(data);
  },
};

export const feedbacksAdminApi = {
  listFeedbacks: async (params: {
    keyword?: string;
    status?: FeedbackStatus;
    feedback_type?: AdminFeedback['type'];
    page?: number;
    page_size?: number;
    sort?: string;
    sort_by?: string;
    sort_order?: SortOrder;
  }) => {
    const { data } = await http.get<PaginatedResponse<AdminFeedback>>('/feedbacks', { params });
    return {
      ...data,
      items: data.items.map(normalizeAdminFeedback),
    };
  },
  updateFeedbackStatus: async (feedbackId: number, status: FeedbackStatus) => {
    const { data } = await http.patch<AdminFeedback>(`/feedbacks/${feedbackId}`, { status });
    return normalizeAdminFeedback(data);
  },
};

export const reviewLikesAdminApi = {
  listReviewLikes: async (params: {
    keyword?: string;
    page?: number;
    page_size?: number;
    sort?: string;
    sort_by?: string;
    sort_order?: SortOrder;
  }) => {
    const { data } = await http.get<PaginatedResponse<AdminReviewLike>>('/review-likes', { params });
    return {
      ...data,
      items: data.items.map(normalizeAdminReviewLike),
    };
  },
};

export const promotionsApi = {
  listPromotions: async (params: { keyword?: string; is_active?: boolean; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<Promotion>>('/promotions', { params });
    return data;
  },
  createPromotion: async (payload: PromotionPayload) => {
    const { data } = await http.post<Promotion>('/promotions', payload);
    return data;
  },
  updatePromotion: async (promotionId: number, payload: Partial<PromotionPayload>) => {
    const { data } = await http.patch<Promotion>(`/promotions/${promotionId}`, payload);
    return data;
  },
  deletePromotion: async (promotionId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/promotions/${promotionId}`);
    return data;
  },
};

export const couponTemplatesApi = {
  listCouponTemplates: async (params: { keyword?: string; enabled?: boolean; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<CouponTemplate>>('/marketing/coupon-templates', { params });
    return data;
  },
  getCouponTemplate: async (templateId: number) => {
    const { data } = await http.get<CouponTemplate>(`/marketing/coupon-templates/${templateId}`);
    return data;
  },
  createCouponTemplate: async (payload: CouponTemplatePayload) => {
    const { data } = await http.post<CouponTemplate>('/marketing/coupon-templates', payload);
    return data;
  },
  updateCouponTemplate: async (templateId: number, payload: Partial<CouponTemplatePayload>) => {
    const { data } = await http.put<CouponTemplate>(`/marketing/coupon-templates/${templateId}`, payload);
    return data;
  },
  deleteCouponTemplate: async (templateId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/marketing/coupon-templates/${templateId}`);
    return data;
  },
  issueCouponTemplate: async (templateId: number, payload: CouponIssuePayload) => {
    const { data } = await http.post<CouponIssueResult>(`/marketing/coupon-templates/${templateId}/issue`, payload);
    return data;
  },
  listCouponTemplateClaims: async (templateId: number, params?: { keyword?: string; status?: CouponTemplateClaimRecord['status']; page?: number; page_size?: number }) => {
    const { data } = await http.get<PaginatedResponse<CouponTemplateClaimRecord>>(`/marketing/coupon-templates/${templateId}/user-coupons`, { params });
    return data;
  },
};

export const seckillApi = {
  listSeckills: async (params: { keyword?: string; enabled?: boolean; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<Seckill>>('/marketing/seckill', { params });
    return data;
  },
  getSeckill: async (seckillId: number) => {
    const { data } = await http.get<Seckill>(`/marketing/seckill/${seckillId}`);
    return data;
  },
  createSeckill: async (payload: SeckillPayload) => {
    const { data } = await http.post<Seckill>('/marketing/seckill', payload);
    return data;
  },
  updateSeckill: async (seckillId: number, payload: Partial<SeckillPayload>) => {
    const { data } = await http.put<Seckill>(`/marketing/seckill/${seckillId}`, payload);
    return data;
  },
  deleteSeckill: async (seckillId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/marketing/seckill/${seckillId}`);
    return data;
  },
  finishSeckill: async (seckillId: number) => {
    const { data } = await http.post<Seckill>(`/marketing/seckill/${seckillId}/finish`);
    return data;
  },
};

export const paymentConfigsApi = {
  listPaymentConfigs: async (params: { channel?: PaymentChannel; is_active?: boolean; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<PaymentConfig>>('/payment-configs', { params });
    return data;
  },
  createPaymentConfig: async (payload: PaymentConfigPayload) => {
    const { data } = await http.post<PaymentConfig>('/payment-configs', payload);
    return data;
  },
  updatePaymentConfig: async (configId: number, payload: Partial<PaymentConfigPayload>) => {
    const { data } = await http.patch<PaymentConfig>(`/payment-configs/${configId}`, payload);
    return data;
  },
  activatePaymentConfig: async (configId: number, isActive = true) => {
    const { data } = await http.post<PaymentConfig>(`/payment-configs/${configId}/activate`, { is_active: isActive });
    return data;
  },
  deletePaymentConfig: async (configId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/payment-configs/${configId}`);
    return data;
  },
  reserveCredentialUpload: async (configId: number, payload: PaymentCredentialUploadReservationPayload) => {
    const { data } = await http.post<PaymentCredentialUploadReservationResponse>(`/payment-configs/${configId}/credentials/reserve-upload`, payload);
    return data;
  },
  uploadReservedCredential: async (uploadUrl: string, rawText: string) => {
    const target = uploadUrl.startsWith('http') ? uploadUrl : `${http.defaults.baseURL || ''}${uploadUrl}`;
    const response = await fetch(target, {
      method: 'PUT',
      headers: {
        'Content-Type': 'text/plain;charset=UTF-8',
      },
      body: rawText,
    });
    if (!response.ok) {
      throw new Error('证书内容上传失败');
    }
    return response;
  },
  bindUploadedCredential: async (configId: number, payload: PaymentCredentialBindUploadPayload) => {
    const { data } = await http.post<PaymentCredentialBindUploadResponse>(`/payment-configs/${configId}/credentials/bind-upload`, payload);
    return data;
  },
  listCredentialAssets: async (configId: number) => {
    const { data } = await http.get<PaymentCredentialAssetListResponse>(`/payment-configs/${configId}/credentials/assets`);
    return data;
  },
  deleteCredentialAsset: async (configId: number, fieldName: string, deleteFile = false) => {
    const { data } = await http.delete<PaymentCredentialDeleteResponse>(`/payment-configs/${configId}/credentials/assets/${fieldName}`, {
      params: { delete_file: deleteFile },
    });
    return data;
  },
};

export const pointsRulesApi = {
  getRules: async () => {
    const { data } = await http.get<PointsRuleListResponse>('/settings/points-rules');
    return data;
  },
  updateRules: async (items: PointsRuleUpdateItem[]) => {
    const { data } = await http.put<PointsRuleListResponse>('/settings/points-rules', { items });
    return data;
  },
};

export const pointsExchangeAdminApi = {
  getSettings: async () => {
    const { data } = await http.get<PointsExchangeSettings>('/settings/points-exchange');
    return data;
  },
  updateSettings: async (payload: PointsExchangeSettings) => {
    const { data } = await http.put<PointsExchangeSettings>('/settings/points-exchange', payload);
    return data;
  },
  getDashboard: async () => {
    const { data } = await http.get<PointsExchangeDashboard>('/points-exchange/dashboard');
    return data;
  },
};

export const orderFulfillmentSettingsApi = {
  getSettings: async () => {
    const { data } = await http.get<OrderFulfillmentSettingsResponse>('/settings/order-fulfillment');
    return data;
  },
  updateSettings: async (payload: { auto_confirm_days: number }) => {
    const { data } = await http.put<OrderFulfillmentSettingsResponse>('/settings/order-fulfillment', payload);
    return data;
  },
};

export const tagsApi = {
  listTags: async (params: { keyword?: string; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<TagLibrary>>('/tags', { params });
    return data;
  },
  getTag: async (tagId: number) => {
    const { data } = await http.get<TagLibrary>(`/tags/${tagId}`);
    return data;
  },
  createTag: async (payload: TagLibraryPayload) => {
    const { data } = await http.post<TagLibrary>('/tags', payload);
    return data;
  },
  updateTag: async (tagId: number, payload: Partial<TagLibraryPayload>) => {
    const { data } = await http.patch<TagLibrary>(`/tags/${tagId}`, payload);
    return data;
  },
  deleteTag: async (tagId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/tags/${tagId}`);
    return data;
  },
};

export const announcementsApi = {
  listAnnouncements: async (params: { enabled?: boolean; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<Announcement>>('/announcements', { params });
    return data;
  },
  listEnabledAnnouncements: async () => {
    const { data } = await http.get<Announcement[]>('/announcements', { params: { enabled: true } });
    return data;
  },
  createAnnouncement: async (payload: AnnouncementPayload) => {
    const { data } = await http.post<Announcement>('/announcements', payload);
    return data;
  },
  updateAnnouncement: async (announcementId: number, payload: Partial<AnnouncementPayload>) => {
    const { data } = await http.put<Announcement>(`/announcements/${announcementId}`, payload);
    return data;
  },
  getAnnouncementReferences: async (announcementId: number) => {
    const { data } = await http.get<AnnouncementReferenceResponse>(`/announcements/${announcementId}/references`);
    return data;
  },
  deleteAnnouncement: async (announcementId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/announcements/${announcementId}`);
    return data;
  },
};

export const pagesApi = {
  listPages: async (params: { keyword?: string; status?: string; terminal_type?: TerminalType; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<PageEntity>>('/pages', { params });
    return data;
  },
  createPage: async (payload: PagePayload) => {
    const { data } = await http.post<PageEntity>('/pages', payload);
    return data;
  },
  getPage: async (pageId: number) => {
    const { data } = await http.get<PageEntity>(`/pages/${pageId}`);
    return data;
  },
  updatePage: async (pageId: number, payload: Partial<PagePayload>) => {
    const { data } = await http.put<PageEntity>(`/pages/${pageId}`, payload);
    return data;
  },
  deletePage: async (pageId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/admin/page/${pageId}`, {
      headers: { 'X-Skip-Global-Error': '1' },
    });
    return data;
  },
  getPageNavigation: async (pageId: number) => {
    const { data } = await http.get<PageNavigationConfig>(`/pages/${pageId}/navigation`);
    return data;
  },
  getPublishedPageNavigation: async (pageId: number) => {
    const { data } = await http.get<PageNavigationConfig>(`/pages/${pageId}/navigation/published`);
    return data;
  },
  updatePageNavigation: async (pageId: number, payload: PageNavigationConfig) => {
    const { data } = await http.put<PageNavigationConfig>(`/pages/${pageId}/navigation`, payload);
    return data;
  },
  publishPage: async (pageId: number) => {
    const { data } = await http.post<PageEntity>(`/pages/${pageId}/publish`);
    return data;
  },
  getPublishedPage: async (pageId: number) => {
    const { data } = await http.get<PublishedPageResponse>(`/pages/${pageId}/published`);
    return data;
  },
  getPublishedPageBySlug: async (slug: string) => {
    const { data } = await http.get<PublishedPageResponse>(`/pages/published/by-slug/${slug}`);
    return data;
  },
  createPreviewSession: async (pageId: number) => {
    const { data } = await http.post<PagePreviewSession>(`/pages/${pageId}/preview-session`);
    return data;
  },
  createPageFromTemplate: async (payload: PageFromTemplatePayload) => {
    const { data } = await http.post<PageEntity>('/pages/from-template', payload);
    return data;
  },
};

export const pagePreviewSettingsApi = {
  getSettings: async () => {
    const { data } = await http.get<PagePreviewSettings>('/settings/page-preview');
    return data;
  },
  updateSettings: async (payload: PagePreviewSettings) => {
    const { data } = await http.put<PagePreviewSettings>('/settings/page-preview', payload);
    return data;
  },
};

export const siteSettingsApi = {
  getSettings: async () => {
    const { data } = await http.get<SiteSettings>('/settings/page-preview/site-editor');
    return data;
  },
  getSettingsQuietly: async () => {
    const { data } = await http.get<SiteSettings>('/settings/page-preview/site-editor', { headers: { 'X-Skip-Global-Error': '1' } });
    return data;
  },
  updateSettings: async (payload: SiteSettings) => {
    const { data } = await http.put<SiteSettings>('/settings/page-preview/site-editor', payload);
    return data;
  },
};

function parseDownloadFileName(contentDisposition?: string) {
  if (!contentDisposition) {
    return 'youzan-client.zip';
  }
  const utf8Match = contentDisposition.match(/filename\*=UTF-8''([^;]+)/i);
  if (utf8Match?.[1]) {
    return decodeURIComponent(utf8Match[1]);
  }
  const basicMatch = contentDisposition.match(/filename="?([^";]+)"?/i);
  if (basicMatch?.[1]) {
    return basicMatch[1];
  }
  return 'youzan-client.zip';
}

export const clientExportApi = {
  getConfig: async () => {
    const { data } = await http.get<ClientExportConfig>('/export/client/config');
    return data;
  },
  getConfigQuietly: async () => {
    const { data } = await http.get<ClientExportConfig>('/export/client/config', { headers: { 'X-Skip-Global-Error': '1' } });
    return data;
  },
  exportClient: async (payload: ClientExportPayload) => {
    const response = await http.post('/export/client', payload, { responseType: 'blob' });
    return {
      blob: response.data as Blob,
      fileName: parseDownloadFileName(response.headers['content-disposition']),
    };
  },
};

export const templatesApi = {
  listTemplates: async (params: { keyword?: string; page?: number; page_size?: number; sort_by?: string; sort_order?: SortOrder }) => {
    const { data } = await http.get<PaginatedResponse<PageTemplateEntity>>('/templates', { params });
    return data;
  },
  getTemplate: async (templateId: number) => {
    const { data } = await http.get<PageTemplateEntity>(`/templates/${templateId}`);
    return data;
  },
  saveTemplate: async (payload: SaveTemplatePayload) => {
    const { data } = await http.post<PageTemplateEntity>('/templates', payload);
    return data;
  },
  updateTemplate: async (templateId: number, payload: UpdateTemplatePayload) => {
    const { data } = await http.put<PageTemplateEntity>(`/templates/${templateId}`, payload);
    return data;
  },
  instantiateTemplate: async (templateId: number, payload: InstantiateTemplatePayload) => {
    const { data } = await http.post<PageEntity>(`/templates/${templateId}/instantiate`, payload);
    return data;
  },
  deleteTemplate: async (templateId: number) => {
    const { data } = await http.delete<{ detail: string }>(`/templates/${templateId}`);
    return data;
  },
};
