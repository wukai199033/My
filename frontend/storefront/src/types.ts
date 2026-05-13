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
  | 'BottomNavigation'
  | 'ScrollNotice'
  | 'Tag'
  | 'CountdownTimer'
  | 'CouponCard'
  | 'SearchBar'
  | 'Spacer'
  | 'Grid'
  | 'CouponBanner'
  | 'PaymentButton'
  | 'FreightCalculator'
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

export interface BackendPageNode {
  id: string;
  type: ComponentType | string;
  props: Record<string, unknown>;
  style: Record<string, string | number>;
  layout: Record<string, string | number>;
  children: BackendPageNode[];
}

export interface NavigationLink {
  type: 'page' | 'url' | 'phone' | 'miniProgram';
  value: string;
}

export interface NavigationConfig {
  tabs: Array<{ label: string; icon: string; link: NavigationLink }>;
  activeColor: string;
  inactiveColor: string;
  defaultActive: number;
  backgroundColor: string;
}

export interface PageSchemaPayload {
  source: string;
  id: number;
  slug: string;
  terminal_type: string;
  schema: BackendPageNode;
  navigation?: NavigationConfig | null;
  version: number;
  published_at?: string | null;
  expires_at?: string | null;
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
  default_navigation: NavigationConfig;
  route_bindings: SiteRouteBinding[];
  legal_documents: SiteLegalDocuments;
  updated_at?: string | null;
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

export interface CouponTemplate {
  id: number;
  name: string;
  type: 'discount' | 'rate' | 'fixed';
  value: string | number;
  min_order_amount: string | number;
  valid_days: number;
  total_quantity: number;
  issued_quantity: number;
  used_quantity: number;
  per_user_limit: number;
  goods_scope: string;
  scope_detail?: Record<string, unknown> | null;
  description?: string | null;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProductSkuSpec {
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
  price: string | number;
  market_price?: string | number | null;
  stock: number;
  image?: string | null;
  is_default: boolean;
  specs: ProductSkuSpec[];
}

export interface ProductPromotionPreview {
  template_id: number;
  template_name: string;
  goods_scope: 'all' | 'category' | 'products';
  template_type: 'discount' | 'rate' | 'fixed';
  value: string | number;
  min_order_amount: string | number;
  badge_text: string;
  discount_label: string;
  discounted_price: string | number;
}

export interface ProductSeckillPreview {
  activity_id: number;
  status: 'upcoming' | 'ongoing' | 'ended';
  label: string;
  seckill_price: string | number;
  original_price: string | number;
  start_time: string;
  end_time: string;
}

export interface Product {
  id: number;
  category_id?: number | null;
  name: string;
  slug: string;
  subtitle?: string | null;
  description?: string | null;
  price: string | number;
  market_price?: string | number | null;
  stock: number;
  sales_count: number;
  cover_image?: string | null;
  images?: string[] | null;
  status: string;
  sku_count: number;
  freight_template_id?: number | null;
  weight?: string | number;
  is_points_exchange_enabled?: boolean;
  points_exchange_price_type?: 'money' | 'points' | 'money_points';
  points_exchange_points?: number;
  points_exchange_cash_amount?: string | number;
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
  average_rating?: string | number;
  total_reviews?: number;
  promotion_preview?: ProductPromotionPreview | null;
  seckill_preview?: ProductSeckillPreview | null;
  specs?: Array<{ id: number; name: string; values: Array<{ id: number; value: string }> }>;
  skus?: ProductSku[];
}

export interface ReviewSummaryBreakdownItem {
  star: number;
  count: number;
  percentage: string | number;
}

export interface ReviewSummary {
  average_rating: string | number;
  total_reviews: number;
  latest_count: number;
  breakdown: ReviewSummaryBreakdownItem[];
}

export interface ReviewAuthor {
  nickname: string;
  avatar_url?: string | null;
}

export interface ProductReview {
  id: number;
  product_id: number;
  order_id: number;
  order_item_id: number;
  rating: number;
  content: string;
  images: string[];
  is_anonymous: boolean;
  status: string;
  like_count: number;
  liked: boolean;
  created_at: string;
  author: ReviewAuthor;
}

export interface ProductReviewListResponse {
  items: ProductReview[];
  total: number;
  page: number;
  page_size: number;
  sort_by: string;
  summary: ReviewSummary;
}

export interface ReviewPermissionItem {
  order_id: number;
  order_item_id: number;
  order_no: string;
  sku_label?: string | null;
  product_name: string;
  product_image?: string | null;
}

export interface ReviewPermissionResponse {
  can_review: boolean;
  pending_items: ReviewPermissionItem[];
}

export interface ReviewLikeToggleResponse {
  review_id: number;
  liked: boolean;
  like_count: number;
}

export interface FeedbackEntry {
  id: number;
  type: 'suggestion' | 'bug' | 'other';
  content: string;
  images: string[];
  contact?: string | null;
  status: string;
  created_at: string;
}

export interface CartItem {
  id: number;
  product_id: number;
  sku_id: number;
  quantity: number;
  freight_template_id?: number | null;
  product_name: string;
  product_slug: string;
  product_status: string;
  cover_image?: string | null;
  price: string | number;
  market_price?: string | number | null;
  stock: number;
  sku_code: string;
  sku_image?: string | null;
  specs: ProductSkuSpec[];
  weight?: string | number;
  created_at: string;
  updated_at: string;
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
  price: string | number;
  market_price?: string | number | null;
  stock: number;
  sku_code: string;
  sku_image?: string | null;
  specs: ProductSkuSpec[];
  created_at: string;
  updated_at: string;
}

export interface OrderItem {
  id: number;
  product_id: number;
  sku_id?: number | null;
  product_name: string;
  sku_code?: string | null;
  sku_image?: string | null;
  sku_specs?: ProductSkuSpec[] | null;
  unit_price: string | number;
  quantity: number;
  subtotal: string | number;
}

export interface Order {
  id: number;
  order_no: string;
  customer_id: number;
  user_id?: number | null;
  business_type?: 'normal' | 'points_exchange';
  status: string;
  payment_status: string;
  shipping_status: string;
  user_address_id?: number | null;
  total_amount: string | number;
  freight_amount: string | number;
  discount_amount: string | number;
  payable_amount: string | number;
  points_amount?: number;
  cash_amount?: string | number;
  remark?: string | null;
  tracking_number?: string | null;
  is_waybill_printed?: boolean;
  logistics_company?: {
    id: number;
    name: string;
    code: string;
    icon?: string | null;
    enabled: boolean;
  } | null;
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
  created_at?: string | null;
  updated_at?: string | null;
  items: OrderItem[];
}

export interface PaginatedOrdersResponse {
  items: Order[];
  total: number;
  page: number;
  page_size: number;
}

export interface OrderTrackingEvent {
  time: string;
  status: string;
  content: string;
  location?: string | null;
  node_name?: string | null;
}

export interface OrderTrackingSnapshot {
  order_id: number;
  order_no: string;
  tracking_number: string;
  logistics_company?: {
    id: number;
    name: string;
    code: string;
    icon?: string | null;
    enabled: boolean;
  } | null;
  latest_status: string;
  latest_status_text: string;
  status_hint: string;
  estimated_delivery_text?: string | null;
  signed: boolean;
  exception: boolean;
  can_confirm_receipt: boolean;
  last_sync_at: string;
  tracks: OrderTrackingEvent[];
}

export type PaymentChannel = 'wechat_pay' | 'alipay' | 'bank_card';
export type StorefrontPaymentChannel = Exclude<PaymentChannel, 'bank_card'>;

export interface ActivePaymentConfig {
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

export type ReturnStatus =
  | 'pending'
  | 'in_transit'
  | 'signed'
  | 'exception';

export interface AfterSaleTypeOption {
  code: string;
  name: string;
  validity_days: number;
  evidence_template?: Record<string, unknown> | null;
}

export interface AfterSaleEligibility {
  order_item_id: number;
  can_apply: boolean;
  expired: boolean;
  expire_at?: string | null;
  available_types: AfterSaleTypeOption[];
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
  refund_no: string;
  amount: string | number;
  status: 'pending' | 'success' | 'failed';
  refunded_at?: string | null;
  remark?: string | null;
}

export interface AfterSaleListItem {
  id: number;
  after_sale_no: string;
  order_id: number;
  order_item_id: number;
  type: AfterSaleType;
  service_type_code?: string | null;
  reason: string;
  description?: string | null;
  images?: string[] | null;
  status: AfterSaleStatus;
  flow_status: number;
  status_version: number;
  trace_id?: string | null;
  refund_amount: string | number;
  compensation_amount: string | number;
  return_logistics_company?: string | null;
  return_tracking_no?: string | null;
  return_status: ReturnStatus;
  return_address_token?: string | null;
  tags?: string[] | null;
  is_highlighted: boolean;
  inspection_status?: string | null;
  inspection_tracking_no?: string | null;
  inspection_photos?: string[] | null;
  inspection_note?: string | null;
  inspection_reject_reason?: string | null;
  inspection_sensitive_hit: boolean;
  inspection_operator?: string | null;
  inspection_completed_at?: string | null;
  order_no?: string | null;
  customer_name?: string | null;
  customer_account?: string | null;
  product_name?: string | null;
  sku_image?: string | null;
  delivery_contact?: string | null;
  delivery_phone?: string | null;
  delivery_province?: string | null;
  delivery_city?: string | null;
  delivery_district?: string | null;
  delivery_detail?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AfterSaleDetail extends AfterSaleListItem {
  order: Order;
  order_item: OrderItem;
  logs: AfterSaleLog[];
  evidences: AfterSaleEvidence[];
  refund_records: RefundRecord[];
  return_warehouse?: {
    id: number;
    name: string;
    address: string;
    contact: string;
    phone: string;
  } | null;
  return_address_snapshot?: Record<string, unknown> | null;
  return_tracks?: Array<{ time: string; status: string; content: string }> | null;
  estimated_refund_arrival_text?: string | null;
}

export interface AfterSaleReturnShipSubmitResult {
  id: number;
  after_sale_no: string;
  status: AfterSaleStatus;
  flow_status: number;
  status_version: number;
  return_status: ReturnStatus;
  return_logistics_company?: string | null;
  return_tracking_no?: string | null;
  finished_at?: string | null;
  updated_at: string;
}

export interface AfterSaleMetaResponse {
  reason_options: string[];
  eligibility?: AfterSaleEligibility | null;
}

export interface LogisticsValidationResponse {
  valid: boolean;
  company: string;
  tracking_no: string;
  message: string;
}

export interface MemberLevel {
  id: number;
  name: string;
  code: string;
  icon?: string | null;
}

export interface StoreProfile {
  user_id: number;
  customer_id: number;
  username: string;
  email: string;
  phone?: string | null;
  avatar_url?: string | null;
  level?: MemberLevel | null;
  points: number;
  coupon_count: number;
  available_coupon_count: number;
  order_count: number;
}

export interface PointsExchangeSettings {
  enabled: boolean;
  rules_text?: string | null;
  updated_at?: string | null;
}

export interface PointsRecord {
  id: number;
  customer_id: number;
  type: 'earn' | 'spend' | 'adjust';
  points_change: number;
  balance_after: number;
  description?: string | null;
  source: string;
  created_at: string;
}

export interface UserAddress {
  id: number;
  customer_id: number;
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

export interface UserAddressPayload {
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

export interface RegionSelection {
  province_code: string;
  city_code: string;
  district_code: string;
  province: string;
  city: string;
  district: string;
}

export interface FreightRule {
  regions: string[];
  first_piece?: string | number | null;
  first_price?: string | number | null;
  extra_piece?: string | number | null;
  extra_price?: string | number | null;
  free_shipping: boolean;
  condition?: string | null;
}

export interface FreightTemplate {
  id: number;
  name: string;
  billing_type: 'by_piece' | 'by_weight';
  rules: FreightRule[];
  is_default: boolean;
  created_at: string;
  updated_at: string;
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
  billing_type: 'by_piece' | 'by_weight';
  freight: string | number;
  amount: string | number;
  matched_regions: string[];
  free_shipping: boolean;
  condition?: string | null;
}

export interface ApiEnvelope<T> {
  code: number;
  message: string;
  data: T;
}

export interface UserCoupon {
  id: number;
  template_id: number;
  customer_id: number;
  status: string;
  valid_from: string;
  expires_at: string;
  used_at?: string | null;
  created_at: string;
  updated_at: string;
  template_name: string;
  template_type: string;
  template_value: string | number;
  min_order_amount: string | number;
  goods_scope: string;
  scope_detail?: Record<string, unknown> | null;
}

export interface FormSubmissionPayload {
  page_id?: number | null;
  page_slug?: string | null;
  form_id?: string | null;
  form_title?: string | null;
  data: Record<string, unknown>;
}

export interface Announcement {
  id: number;
  content: string;
  link?: NavigationLink | null;
  sort_order: number;
  enabled: boolean;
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
  unread_count: number;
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

export interface CustomerServiceAvailability {
  online: boolean;
  active_staff_count: number;
  working_hours: string;
  message: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}
