import type {
  ActivePaymentConfig,
  ApiEnvelope,
  Announcement,
  AfterSaleDetail,
  AfterSaleMetaResponse,
  AfterSaleReturnShipSubmitResult,
  AfterSaleListItem,
  CartItem,
  CouponTemplate,
  CustomerServiceConversation,
  CustomerServiceAvailability,
  CustomerServiceMessage,
  FavoriteItem,
  FreightCalculatePayload,
  FreightCalculateResult,
  FreightTemplate,
  FormSubmissionPayload,
  FeedbackEntry,
  Order,
  OrderTrackingSnapshot,
  PaginatedOrdersResponse,
  PageSchemaPayload,
  Product,
  ProductReview,
  ProductReviewListResponse,
  ProductCategory,
  PointsExchangeSettings,
  PointsRecord,
  RegionNode,
  ReviewLikeToggleResponse,
  ReviewPermissionResponse,
  StorefrontPaymentChannel,
  StoreProfile,
  SiteSettings,
  TokenResponse,
  UserAddress,
  UserAddressPayload,
  UserCoupon,
  LogisticsValidationResponse,
} from '../types';
import { buildIdempotencyHeader, normalizeAssetUrl, request, uploadFile } from '../utils/http';

function unwrapEnvelope<T>(response: ApiEnvelope<T>) {
  if (response.code !== 0) {
    throw new Error(response.message || 'Request failed');
  }
  return response.data;
}

type QueryValue = string | number | boolean | null | undefined | Array<string | number | boolean>;
type SearchQuery = Record<string, QueryValue>;
type StoreOrderSortBy = 'created_at' | 'updated_at' | 'payable_amount' | 'status' | 'order_no';
type StoreOrderItemPayload = {
  product_id: number;
  sku_id: number;
  quantity: number;
};
type StoreOrderCreatePayload = {
  address_id: number;
  items: StoreOrderItemPayload[];
  promotion_id?: number | null;
  user_coupon_id?: number | null;
  seckill_id?: number | null;
};
type PaymentCredential = Record<string, unknown>;
type UploadMediaKind = 'review' | 'feedback' | 'after-sale' | 'avatar';
type UploadMediaResponseMap = {
  review: { image_url: string };
  feedback: { image_url: string };
  'after-sale': { image_url: string };
  avatar: { avatar_url: string };
};

const STORE_UPLOAD_ENDPOINTS: Record<UploadMediaKind, string> = {
  review: '/store/uploads/review-image',
  feedback: '/store/uploads/feedback-image',
  'after-sale': '/store/uploads/after-sale-image',
  avatar: '/user/avatar/upload',
};

function buildSearchQuery(params?: SearchQuery) {
  const search = new URLSearchParams();
  Object.entries(params || {}).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      search.set(key, Array.isArray(value) ? value.join(',') : String(value));
    }
  });
  const query = search.toString();
  return query ? `?${query}` : '';
}

async function uploadStoreMedia<K extends UploadMediaKind>(kind: K, filePath: string): Promise<UploadMediaResponseMap[K]> {
  const response = await uploadFile<ApiEnvelope<UploadMediaResponseMap[K]>>({
    url: STORE_UPLOAD_ENDPOINTS[kind],
    filePath,
    name: 'file',
    auth: true,
  });
  return unwrapEnvelope(response);
}

function normalizeCustomerServiceConversation(conversation: CustomerServiceConversation): CustomerServiceConversation {
  return {
    ...conversation,
    customer_avatar_url: normalizeAssetUrl(conversation.customer_avatar_url || null),
  };
}

function normalizeCustomerServiceMessage(message: CustomerServiceMessage): CustomerServiceMessage {
  return {
    ...message,
    sender_avatar_url: normalizeAssetUrl(message.sender_avatar_url || null),
  };
}

export const storefrontApi = {
  login: (username: string, password: string, signal?: AbortSignal) => request<TokenResponse>({ url: '/auth/login', method: 'POST', data: { username, password }, signal }),
  register: (payload: { username: string; email: string; phone?: string; password: string }, signal?: AbortSignal) =>
    request({ url: '/auth/register', method: 'POST', data: payload, signal }),
  getPublishedSiteSettings: (signal?: AbortSignal) => request<SiteSettings>({ url: '/pages/site-settings/published', signal }),
  getPageBySlug: (slug: string, signal?: AbortSignal) => request<PageSchemaPayload>({ url: `/pages/published/by-slug/${encodeURIComponent(slug)}`, signal }),
  getPreviewPage: (previewToken: string, signal?: AbortSignal) => request<PageSchemaPayload>({ url: `/pages/preview/${encodeURIComponent(previewToken)}`, signal }),
  getPublishedPageNavigation: (pageId: number, signal?: AbortSignal) => request<PageSchemaPayload['navigation']>({ url: `/pages/${pageId}/navigation/published`, signal }),
  listProducts: (params: SearchQuery, signal?: AbortSignal) =>
    request<{ items: Product[]; total: number; page: number; page_size: number }>({ url: `/products${buildSearchQuery(params)}`, signal }),
  getProduct: (productId: number, signal?: AbortSignal) => request<Product>({ url: `/products/${productId}`, signal }),
  listProductReviews: (productId: number, params?: { page?: number; page_size?: number; sort_by?: 'latest' | 'likes' }, signal?: AbortSignal) => {
    const search = new URLSearchParams();
    Object.entries(params || {}).forEach(([key, value]) => {
      if (value !== undefined && value !== null) {
        search.set(key, String(value));
      }
    });
    const query = search.toString();
    return request<ProductReviewListResponse>({ url: `/store/products/${productId}/reviews${query ? `?${query}` : ''}`, signal });
  },
  getReviewPermission: (productId: number, signal?: AbortSignal) =>
    request<ReviewPermissionResponse>({ url: `/store/products/${productId}/review-permission`, auth: true, signal }),
  createProductReview: (payload: {
    product_id: number;
    order_id: number;
    order_item_id: number;
    rating: number;
    content: string;
    images: string[];
    is_anonymous: boolean;
  }) => request<ProductReview>({ url: '/store/reviews', method: 'POST', data: payload, auth: true }),
  toggleReviewLike: (reviewId: number) => request<ReviewLikeToggleResponse>({ url: `/store/reviews/${reviewId}/like`, method: 'POST', auth: true }),
  uploadMedia: (kind: UploadMediaKind, filePath: string) => uploadStoreMedia(kind, filePath),
  uploadReviewImage: (filePath: string) => uploadStoreMedia('review', filePath),
  uploadFeedbackImage: (filePath: string) => uploadStoreMedia('feedback', filePath),
  uploadAfterSaleImage: (filePath: string) => uploadStoreMedia('after-sale', filePath),
  listCategories: (params?: SearchQuery, signal?: AbortSignal) => request<ProductCategory[]>({ url: `/categories${buildSearchQuery(params)}`, signal }),
  listCategoryTree: (params?: SearchQuery, signal?: AbortSignal) => request<ProductCategory[]>({ url: `/categories/tree${buildSearchQuery(params)}`, signal }),
  listAnnouncements: (signal?: AbortSignal) => request<Announcement[]>({ url: '/announcements?enabled=true', signal }),
  getCart: () => request<CartItem[]>({ url: '/cart', auth: true }),
  addCartItem: (payload: { product_id: number; sku_id: number; quantity: number }) => request<CartItem>({ url: '/cart/items', method: 'POST', data: payload, auth: true }),
  updateCartItem: (itemId: number, quantity: number) => request<CartItem>({ url: `/cart/items/${itemId}`, method: 'PUT', data: { quantity }, auth: true }),
  deleteCartItem: (itemId: number) => request<{ detail: string }>({ url: `/cart/items/${itemId}`, method: 'DELETE', auth: true }),
  clearCart: () => request<{ detail: string }>({ url: '/cart/clear', method: 'POST', auth: true }),
  listFavorites: () => request<FavoriteItem[]>({ url: '/store/favorites', auth: true }),
  addFavoriteItem: (payload: { product_id: number; sku_id: number }) => request<FavoriteItem>({ url: '/store/favorites', method: 'POST', data: payload, auth: true }),
  deleteFavoriteItem: (favoriteItemId: number) => request<{ detail: string }>({ url: `/store/favorites/${favoriteItemId}`, method: 'DELETE', auth: true }),
  getProfile: async () => unwrapEnvelope(await request<ApiEnvelope<StoreProfile>>({ url: '/user/profile', auth: true })),
  updateProfile: async (payload: { username?: string; phone?: string }) =>
    unwrapEnvelope(await request<ApiEnvelope<StoreProfile>>({ url: '/user/profile', method: 'PATCH', data: payload, auth: true })),
  getCouponCount: async () =>
    unwrapEnvelope(await request<ApiEnvelope<{ available_coupon_count: number }>>({ url: '/user/coupon/count', auth: true })),
  uploadAvatar: (filePath: string) => uploadStoreMedia('avatar', filePath),
  listRegions: () => request<RegionNode[]>({ url: '/regions' }),
  listAddresses: async () => unwrapEnvelope(await request<ApiEnvelope<UserAddress[]>>({ url: '/user/address', auth: true })),
  getDefaultAddress: async () => unwrapEnvelope(await request<ApiEnvelope<UserAddress | null>>({ url: '/user/address/default', auth: true })),
  createAddress: async (payload: UserAddressPayload) =>
    unwrapEnvelope(await request<ApiEnvelope<UserAddress>>({ url: '/user/address', method: 'POST', data: payload, auth: true })),
  updateAddress: async (addressId: number, payload: Partial<UserAddressPayload>) =>
    unwrapEnvelope(await request<ApiEnvelope<UserAddress>>({ url: `/user/address/${addressId}`, method: 'PUT', data: payload, auth: true })),
  deleteAddress: async (addressId: number) =>
    unwrapEnvelope(await request<ApiEnvelope<UserAddress[]>>({ url: `/user/address/${addressId}`, method: 'DELETE', auth: true })),
  setDefaultAddress: async (addressId: number) =>
    unwrapEnvelope(await request<ApiEnvelope<UserAddress>>({ url: `/user/address/${addressId}/default`, method: 'POST', auth: true })),
  listCoupons: () => request<UserCoupon[]>({ url: '/store/coupons', auth: true }),
  getCouponTemplate: (templateId: number, signal?: AbortSignal) => request<CouponTemplate>({ url: `/store/coupon-templates/${templateId}`, signal }),
  claimCouponTemplate: (templateId: number, signal?: AbortSignal) => request<UserCoupon>({ url: `/store/coupon-templates/${templateId}/claim`, method: 'POST', auth: true, signal }),
  listFreightTemplates: (params?: SearchQuery, signal?: AbortSignal) =>
    request<{ items: FreightTemplate[]; total: number; page: number; page_size: number }>({ url: `/freight-templates${buildSearchQuery(params)}`, signal }),
  calculateFreight: (payload: FreightCalculatePayload, signal?: AbortSignal) =>
    request<FreightCalculateResult>({ url: '/freight/calculate', method: 'POST', data: payload, signal }),
  submitForm: (payload: FormSubmissionPayload, signal?: AbortSignal) => request({ url: '/form-submissions', method: 'POST', data: payload, signal }),
  listOrders: (params?: { status?: string; business_type?: 'normal' | 'points_exchange'; keyword?: string; page?: number; page_size?: number; sort_by?: StoreOrderSortBy; sort_order?: 'asc' | 'desc' }) =>
    request<PaginatedOrdersResponse>({ url: `/store/orders${buildSearchQuery(params)}`, auth: true }),
  listPointsExchangeProducts: (params?: SearchQuery, signal?: AbortSignal) =>
    request<{ items: Product[]; total: number; page: number; page_size: number }>({ url: `/store/points-exchange/products${buildSearchQuery(params)}`, signal }),
  getPointsExchangeProduct: (productId: number, signal?: AbortSignal) =>
    request<Product>({ url: `/store/points-exchange/products/${productId}`, signal }),
  getPointsExchangeSettings: (signal?: AbortSignal) =>
    request<PointsExchangeSettings>({ url: '/store/points-exchange/settings', signal }),
  createPointsExchangeVisit: (productId: number) =>
    request<{ detail: string }>({ url: `/store/points-exchange/products/${productId}/visit`, method: 'POST', auth: true }),
  createPointsExchangeOrder: (payload: { product_id: number; sku_id?: number | null; quantity: number; address_id: number; remark?: string }) =>
    request<Order>({
      url: '/store/points-exchange/orders',
      method: 'POST',
      data: payload,
      auth: true,
      header: buildIdempotencyHeader(`points-exchange-${payload.product_id}-${payload.sku_id || 0}-${payload.address_id}`),
    }),
  listPointsRecords: () => request<PointsRecord[]>({ url: '/store/points-exchange/points-records', auth: true }),
  getOrder: (orderId: number) => request<Order>({ url: `/store/orders/${orderId}`, auth: true }),
  getOrderTracking: (orderId: number, forceRefresh = false) =>
    request<OrderTrackingSnapshot>({ url: `/logistics/track/${orderId}${forceRefresh ? '?force_refresh=true' : ''}`, auth: true }),
  createOrder: (payload: StoreOrderCreatePayload) => request<Order>({ url: '/store/orders', method: 'POST', data: payload, auth: true }),
  listActivePaymentConfigs: () => request<ActivePaymentConfig[]>({ url: '/payment-configs/binding/active', auth: true }),
  payOrder: (orderId: number, channel: StorefrontPaymentChannel) =>
    request<{ payment_id: number; channel: string; credential: PaymentCredential }>({ url: `/store/orders/${orderId}/pay`, method: 'POST', data: { channel }, auth: true }),
  cancelOrder: (orderId: number) => request<Order>({ url: `/store/orders/${orderId}/cancel`, method: 'POST', auth: true }),
  confirmReceipt: (orderId: number) => request<Order>({ url: `/store/orders/${orderId}/confirm-receipt`, method: 'POST', auth: true }),
  getAfterSaleMeta: (params?: { order_id?: number; order_item_id?: number }) =>
    request<AfterSaleMetaResponse>({ url: `/after-sales/meta${buildSearchQuery(params)}`, auth: true }),
  validateAfterSaleWaybill: (company: string, tracking_no: string) =>
    request<LogisticsValidationResponse>({ url: `/after-sales/logistics/validate?company=${encodeURIComponent(company)}&tracking_no=${encodeURIComponent(tracking_no)}`, method: 'POST', auth: true }),
  createAfterSale: (payload: {
    order_id: number;
    order_item_id: number;
    type: string;
    reason: string;
    description?: string;
    images: string[];
    refund_amount?: string | number;
  }) => request<AfterSaleDetail>({ url: '/after-sales', method: 'POST', data: payload, auth: true, header: buildIdempotencyHeader(`after-sale-create-${payload.order_item_id}`) }),
  listAfterSales: (params?: { page?: number; page_size?: number; status?: string; type?: string }) =>
    request<{ items: AfterSaleListItem[]; total: number; page: number; page_size: number }>({ url: `/after-sales${buildSearchQuery(params)}`, auth: true }),
  getAfterSale: (afterSaleId: number) => request<AfterSaleDetail>({ url: `/after-sales/${afterSaleId}`, auth: true }),
  submitAfterSaleReturnShip: (afterSaleId: number, payload: { return_logistics_company: string; return_tracking_no: string; return_address_token: string }) =>
    request<AfterSaleReturnShipSubmitResult>({ url: `/after-sales/${afterSaleId}/return-ship`, method: 'PUT', data: payload, auth: true, header: buildIdempotencyHeader(`after-sale-return-ship-${afterSaleId}`) }),
  uploadAfterSaleEvidence: (afterSaleId: number, payload: { type: 'image' | 'video'; url: string }) =>
    request<AfterSaleDetail>({ url: `/after-sales/${afterSaleId}/evidence`, method: 'POST', data: payload, auth: true, header: buildIdempotencyHeader(`after-sale-evidence-${afterSaleId}`) }),
  cancelAfterSale: (afterSaleId: number, reason?: string) =>
    request<AfterSaleDetail>({ url: `/after-sales/${afterSaleId}/cancel`, method: 'POST', data: { reason }, auth: true, header: buildIdempotencyHeader(`after-sale-cancel-${afterSaleId}`) }),
  simulatePaymentSuccess: (channel: string, transactionId: string) => request({ url: `/payment/callback/${channel}`, method: 'POST', data: { transaction_id: transactionId, status: 'success', signature: 'demo' } }),
  createConversation: async (payload: { visitor_identifier: string; customer_id?: number | null }, signal?: AbortSignal) =>
    normalizeCustomerServiceConversation(await request<CustomerServiceConversation>({ url: '/cs/conversations', method: 'POST', data: payload, signal })),
  getCustomerServiceAvailability: (signal?: AbortSignal) => request<CustomerServiceAvailability>({ url: '/cs/availability', signal }),
  listMessages: async (conversationId: number, visitorIdentifier: string, afterId?: number | null, signal?: AbortSignal) =>
    (
      await request<CustomerServiceMessage[]>({
      url: `/cs/conversations/${conversationId}/messages?visitor_identifier=${encodeURIComponent(visitorIdentifier)}${afterId ? `&after_id=${afterId}` : ''}`,
      signal,
    })
    ).map(normalizeCustomerServiceMessage),
  createMessage: async (conversationId: number, visitorIdentifier: string, content: string, clientMessageId?: string, signal?: AbortSignal) =>
    normalizeCustomerServiceMessage(
      await request<CustomerServiceMessage>({
      url: `/cs/conversations/${conversationId}/messages?visitor_identifier=${encodeURIComponent(visitorIdentifier)}`,
      method: 'POST',
      data: { content, message_type: 'text', client_message_id: clientMessageId },
      signal,
    })),
  submitFeedback: (payload: { type: 'suggestion' | 'bug' | 'other'; content: string; images: string[]; contact?: string }) =>
    request<FeedbackEntry>({ url: '/store/feedbacks', method: 'POST', data: payload, auth: true }),
};
