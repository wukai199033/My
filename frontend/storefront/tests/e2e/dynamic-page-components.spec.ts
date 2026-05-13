import { expect, test, type APIRequestContext, type Page, type Response } from '@playwright/test';

type TokenResponse = {
  access_token: string;
  refresh_token: string;
};

type ProductListItem = {
  id: number;
  stock: number;
};

type ProductDetail = {
  id: number;
  price?: number | string;
  stock: number;
  skus?: Array<{ id: number; stock: number; price?: number | string; market_price?: number | string | null }>;
};

type StoreProfile = {
  user_id: number;
  customer_id: number;
  username: string;
  email: string;
  phone?: string | null;
  order_count: number;
  coupon_count: number;
  available_coupon_count: number;
  points: number;
};

type UserAddress = {
  id: number;
  contact?: string;
  phone: string;
  province: string;
  city: string;
  district: string;
  detail: string;
  is_default?: boolean;
  province_code?: string;
  city_code?: string;
  district_code?: string;
};

type Order = {
  id: number;
  payment_status: string;
  status: string;
  items: Array<{ id: number; product_id: number }>;
};

type AfterSaleDetail = {
  id: number;
  status: string;
  type: string;
  reason: string;
  after_sale_no?: string;
  return_tracking_no?: string | null;
};

type AdminAfterSaleMeta = {
  warehouses: Array<{ id: number; name: string }>;
};

type RegionNode = {
  code: string;
  name: string;
  children?: RegionNode[];
};

const apiBaseURL = process.env.PLAYWRIGHT_API_BASE_URL || 'http://127.0.0.1:8000/api';
const adminUsername = process.env.PLAYWRIGHT_ADMIN_USERNAME || 'admin@example.com';
const adminPassword = process.env.PLAYWRIGHT_ADMIN_PASSWORD || 'Admin@123456';
const demoPassword = 'Phone@12345';
const uploadPngBase64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+yF9kAAAAASUVORK5CYII=';

async function adminHeaders(request: APIRequestContext) {
  const response = await request.post(`${apiBaseURL}/auth/login`, {
    data: { username: adminUsername, password: adminPassword },
  });
  expect(response.ok()).toBeTruthy();
  const payload = (await response.json()) as TokenResponse;
  return { Authorization: `Bearer ${payload.access_token}` };
}

async function loginOrRegister(request: APIRequestContext, phone: string) {
  const email = `${phone}@demo.store`;
  const username = `u${phone}`;

  const loginResponse = await request.post(`${apiBaseURL}/auth/login`, {
    data: { username: email, password: demoPassword },
  });
  if (loginResponse.ok()) {
    return (await loginResponse.json()) as TokenResponse;
  }

  const registerResponse = await request.post(`${apiBaseURL}/auth/register`, {
    data: { username, email, phone, password: demoPassword },
  });
  expect(registerResponse.ok()).toBeTruthy();

  const retryLoginResponse = await request.post(`${apiBaseURL}/auth/login`, {
    data: { username: email, password: demoPassword },
  });
  expect(retryLoginResponse.ok()).toBeTruthy();
  return (await retryLoginResponse.json()) as TokenResponse;
}

async function getProfile(request: APIRequestContext, authHeaders: Record<string, string>) {
  const profileResponse = await request.get(`${apiBaseURL}/user/profile`, { headers: authHeaders });
  expect(profileResponse.ok()).toBeTruthy();
  const payload = (await profileResponse.json()) as { code: number; data: StoreProfile };
  return payload.data;
}

async function pickProduct(request: APIRequestContext): Promise<ProductDetail> {
  const listResponse = await request.get(`${apiBaseURL}/products?page=1&page_size=20&status=active`);
  expect(listResponse.ok()).toBeTruthy();
  const listPayload = (await listResponse.json()) as { items: ProductListItem[] };
  const candidate = listPayload.items.find((item) => item.stock > 0);
  expect(candidate).toBeTruthy();

  const detailResponse = await request.get(`${apiBaseURL}/products/${candidate!.id}`);
  expect(detailResponse.ok()).toBeTruthy();
  const detail = (await detailResponse.json()) as ProductDetail;
  expect(detail.skus?.some((item) => item.stock > 0)).toBeTruthy();
  return detail;
}

async function ensureDefaultAddress(request: APIRequestContext, authHeaders: Record<string, string>, phone: string) {
  const defaultResponse = await request.get(`${apiBaseURL}/user/address/default`, { headers: authHeaders });
  expect(defaultResponse.ok()).toBeTruthy();
  const payload = (await defaultResponse.json()) as { code: number; data: UserAddress | null };
  const current = payload.data;
  if (current) {
    return current;
  }

  const regionsResponse = await request.get(`${apiBaseURL}/regions`);
  expect(regionsResponse.ok()).toBeTruthy();
  const regions = (await regionsResponse.json()) as RegionNode[];
  const province = regions.find((item) => item.name === '浙江省') || regions[0];
  const city = province?.children?.find((item) => item.name === '杭州市') || province?.children?.[0];
  const district = city?.children?.find((item) => item.name === '滨江区') || city?.children?.[0];

  expect(province?.code).toBeTruthy();
  expect(city?.code).toBeTruthy();
  expect(district?.code).toBeTruthy();

  const createResponse = await request.post(`${apiBaseURL}/user/address`, {
    headers: authHeaders,
    data: {
      contact: '动态页会员',
      phone,
      province_code: province!.code,
      city_code: city!.code,
      district_code: district!.code,
      province: '浙江省',
      city: '杭州市',
      district: '滨江区',
      detail: '网商路 699 号',
      is_default: true,
    },
  });
  expect(createResponse.ok()).toBeTruthy();
  const created = (await createResponse.json()) as { code: number; data: UserAddress };
  return created.data;
}

async function createPaidOrder(request: APIRequestContext, authHeaders: Record<string, string>, product: ProductDetail, addressId: number) {
  const selectedSku = product.skus?.find((item) => item.stock > 0);
  expect(selectedSku).toBeTruthy();

  const createOrderResponse = await request.post(`${apiBaseURL}/store/orders`, {
    headers: authHeaders,
    data: {
      address_id: addressId,
      items: [{ product_id: product.id, sku_id: selectedSku!.id, quantity: 1 }],
    },
  });
  expect(createOrderResponse.ok()).toBeTruthy();
  const order = (await createOrderResponse.json()) as Order;

  const payResponse = await request.post(`${apiBaseURL}/store/orders/${order.id}/pay`, {
    headers: authHeaders,
    data: { channel: 'wechat_pay' },
  });
  expect(payResponse.ok()).toBeTruthy();
  const payPayload = (await payResponse.json()) as { credential: { out_trade_no: string } };

  const callbackResponse = await request.post(`${apiBaseURL}/payment/callback/wechat_pay`, {
    headers: { 'Content-Type': 'application/json' },
    data: {
      out_trade_no: payPayload.credential.out_trade_no,
      transaction_id: `e2e-wx-${Date.now()}`,
      status: 'success',
      signature: 'demo',
      timestamp: String(Math.floor(Date.now() / 1000)),
      nonce: `e2e-${Date.now()}`,
    },
  });
  expect(callbackResponse.ok()).toBeTruthy();

  await expect
    .poll(async () => {
      const orderResponse = await request.get(`${apiBaseURL}/store/orders/${order.id}`, { headers: authHeaders });
      if (!orderResponse.ok()) return 'missing';
      const latest = (await orderResponse.json()) as Order;
      return `${latest.status}:${latest.payment_status}`;
    })
    .toBe('paid:success');

  return order;
}

async function createPaidReviewableOrder(request: APIRequestContext, authHeaders: Record<string, string>, product: ProductDetail, addressId: number) {
  const order = await createPaidOrder(request, authHeaders, product, addressId);

  await expect
    .poll(async () => {
      const permissionResponse = await request.get(`${apiBaseURL}/store/products/${product.id}/review-permission`, { headers: authHeaders });
      if (!permissionResponse.ok()) return 0;
      const permission = (await permissionResponse.json()) as { pending_items: Array<{ order_id: number }> };
      return permission.pending_items.length;
    })
    .toBeGreaterThan(0);

  return order;
}

async function getAdminAfterSaleMeta(request: APIRequestContext, headers: Record<string, string>) {
  const metaResponse = await request.get(`${apiBaseURL}/admin/after-sales/meta`, { headers });
  expect(metaResponse.ok()).toBeTruthy();
  return (await metaResponse.json()) as AdminAfterSaleMeta;
}

async function seedLoggedInSession(page: Page, token: TokenResponse, profile: StoreProfile) {
  await page.addInitScript(
    ({ accessToken, refreshToken, profilePayload }) => {
      window.localStorage.setItem('storefront_access_token', accessToken);
      window.localStorage.setItem('storefront_refresh_token', refreshToken);
      window.localStorage.setItem('storefront_profile', JSON.stringify(profilePayload));
    },
    {
      accessToken: token.access_token,
      refreshToken: token.refresh_token,
      profilePayload: profile,
    },
  );
}

async function installImageUploadBridge(page: Page) {
  await page.evaluate(
    async ({ base64 }) => {
      const pngBytes = Uint8Array.from(atob(base64), (char) => char.charCodeAt(0));
      const blob = new Blob([pngBytes], { type: 'image/png' });
      const patchUni = () => {
        const uniRef = (window as any).uni;
        if (!uniRef || uniRef.__e2eUploadBridgeInstalled) {
          return Boolean(uniRef?.__e2eUploadBridgeInstalled);
        }
        const originalChooseImage = uniRef.chooseImage?.bind(uniRef);
        const originalUploadFile = uniRef.uploadFile?.bind(uniRef);
        const originalPreviewImage = uniRef.previewImage?.bind(uniRef);

        uniRef.chooseImage = async (options: Record<string, any> = {}) => {
          const tempFiles = Array.from({ length: 1 }, (_, index) => {
            const file = new File([blob], `e2e-upload-${index + 1}.png`, { type: 'image/png' });
            const tempFilePath = URL.createObjectURL(file);
            return { path: tempFilePath, size: file.size, name: file.name, file };
          });
          return {
            errMsg: 'chooseImage:ok',
            tempFilePaths: tempFiles.map((item) => item.path),
            tempFiles,
          };
        };

        uniRef.uploadFile = (options: Record<string, any>) => {
          const controller = new AbortController();
          const task = {
            abort() {
              controller.abort();
            },
          };
          (async () => {
            try {
              const formData = new FormData();
              const response = await fetch(options.filePath);
              const uploadedBlob = await response.blob();
              const filename = options.filePath.includes('feedback') ? 'feedback.png' : 'review.png';
              formData.append(options.name || 'file', uploadedBlob, filename);
              if (options.formData) {
                Object.entries(options.formData).forEach(([key, value]) => formData.append(key, String(value)));
              }
              const uploadResponse = await fetch(options.url, {
                method: 'POST',
                headers: options.header || {},
                body: formData,
                signal: controller.signal,
              });
              const responseText = await uploadResponse.text();
              options.success?.({
                statusCode: uploadResponse.status,
                data: responseText,
                errMsg: uploadResponse.ok ? 'uploadFile:ok' : 'uploadFile:fail',
              });
            } catch (error: any) {
              options.fail?.({ errMsg: error?.message || 'uploadFile:fail' });
            }
          })();
          return task;
        };

        uniRef.previewImage = (options: Record<string, any> = {}) => {
          const currentState = (window as any).__e2ePreviewState || { callCount: 0 };
          (window as any).__e2ePreviewState = {
            callCount: Number(currentState.callCount || 0) + 1,
            urls: Array.isArray(options.urls) ? options.urls.map((item: unknown) => String(item)) : [],
            current: options.current ? String(options.current) : '',
          };
          options.success?.({ errMsg: 'previewImage:ok' });
          return { errMsg: 'previewImage:ok' };
        };

        uniRef.__e2eUploadBridgeInstalled = true;
        uniRef.__e2eUploadBridgeRestore = () => {
          if (originalChooseImage) uniRef.chooseImage = originalChooseImage;
          if (originalUploadFile) uniRef.uploadFile = originalUploadFile;
          if (originalPreviewImage) uniRef.previewImage = originalPreviewImage;
          delete uniRef.__e2eUploadBridgeInstalled;
        };
        return true;
      };

      if (!patchUni()) {
        await new Promise<void>((resolve, reject) => {
          const startedAt = Date.now();
          const timer = window.setInterval(() => {
            if (patchUni()) {
              window.clearInterval(timer);
              resolve();
              return;
            }
            if (Date.now() - startedAt > 5000) {
              window.clearInterval(timer);
              reject(new Error('uni bridge install timeout'));
            }
          }, 50);
        });
      }
    },
    { base64: uploadPngBase64 },
  );
}

async function readUploadedImageUrl(response: Response) {
  const payload = (await response.json()) as { data?: { image_url?: string } };
  expect(payload.data?.image_url).toBeTruthy();
  return String(payload.data?.image_url);
}

async function readPreviewState(page: Page) {
  return page.evaluate(() => {
    const state = (window as any).__e2ePreviewState || {};
    return {
      callCount: Number(state.callCount || 0),
      urls: Array.isArray(state.urls) ? state.urls.map((item: unknown) => String(item)) : [],
      current: state.current ? String(state.current) : '',
    };
  });
}

async function createPublishedDynamicPage(
  request: APIRequestContext,
  headers: Record<string, string>,
  productId: number,
  slug: string,
) {
  const now = Date.now();
  const pageSchema = {
    id: `e2e_root_${now}`,
    type: 'Page',
    props: {},
    style: {},
    layout: { x: 0, y: 0, w: 24, h: 40 },
    children: [
      {
        id: 'e2e_banner',
        type: 'Banner',
        props: {
          slides: [
            { image: 'https://images.unsplash.com/photo-1523381210434-271e8be1f52b?auto=format&fit=crop&w=1200&q=80', alt: 'e2e-banner-1' },
            { image: 'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=1200&q=80', alt: 'e2e-banner-2' },
          ],
          interval: 2500,
        },
        style: {},
        layout: { x: 0, y: 0, w: 24, h: 5 },
        children: [],
      },
      {
        id: 'e2e_grid',
        type: 'Grid',
        props: { columns: 2 },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 6, w: 24, h: 3 },
        children: [
          {
            id: 'e2e_text',
            type: 'Text',
            props: { text: '动态发布页 E2E 文本' },
            style: {},
            layout: { x: 0, y: 0, w: 12, h: 1 },
            children: [],
          },
          {
            id: 'e2e_tag',
            type: 'Tag',
        props: {
          text: 'E2E 标签',
          tagSource: 'manual',
          size: 'middle',
          shape: 'round',
        },
            style: {},
            layout: { x: 12, y: 0, w: 12, h: 1 },
            children: [],
          },
        ],
      },
      {
        id: 'e2e_notice',
        type: 'ScrollNotice',
        props: {
          source: 'manual',
          direction: 'up',
          speed: 24,
          messages: [
            { text: 'E2E 跑马灯 1' },
            { text: 'E2E 跑马灯 2' },
          ],
        },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 10, w: 24, h: 2 },
        children: [],
      },
      {
        id: 'e2e_countdown',
        type: 'CountdownTimer',
        props: {
          title: 'E2E 倒计时',
          endTime: new Date(now + 24 * 60 * 60 * 1000).toISOString(),
        },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 13, w: 24, h: 2 },
        children: [],
      },
      {
        id: 'e2e_products',
        type: 'ProductList',
        props: {
          title: 'E2E 商品列表',
          layout: 'grid',
          limit: 2,
        },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 16, w: 24, h: 6 },
        children: [],
      },
      {
        id: 'e2e_price',
        type: 'ProductPrice',
        props: {
          productSource: 'fixed',
          productId,
          cardStyle: { backgroundColor: '#ffffff', borderRadius: 12 },
        },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 23, w: 24, h: 3 },
        children: [],
      },
      {
        id: 'e2e_spec',
        type: 'ProductSpecSelector',
        props: {
          productSource: 'fixed',
          productId,
          cardStyle: { backgroundColor: '#ffffff', borderRadius: 12 },
        },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 27, w: 24, h: 4 },
        children: [],
      },
      {
        id: 'e2e_add_to_cart',
        type: 'AddToCartButton',
        props: {
          productSource: 'fixed',
          productId,
          buttonText: '加入购物车',
          action: 'add_to_cart',
        },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 32, w: 24, h: 2 },
        children: [],
      },
      {
        id: 'e2e_reviews',
        type: 'ProductReviews',
        props: {
          title: 'E2E 商品评价',
          productSource: 'fixed',
          productId,
          showRatingSummary: true,
          sortBy: 'newest',
          pageSize: 5,
          showLoadMore: true,
          cardStyle: { backgroundColor: '#ffffff', borderRadius: 12 },
        },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 35, w: 24, h: 8 },
        children: [],
      },
      {
        id: 'e2e_review_submit',
        type: 'ReviewSubmitForm',
        props: {
          title: 'E2E 评价提交',
          productSource: 'fixed',
          productId,
          showAnonymousOption: true,
          maxImages: 3,
          submitText: '提交评价',
          successRedirect: { type: 'page', value: `/pages/activity/index?slug=${slug}` },
        },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 44, w: 24, h: 8 },
        children: [],
      },
      {
        id: 'e2e_feedback',
        type: 'FeedbackForm',
        props: {
          title: 'E2E 意见反馈',
          showContactField: true,
          showImageUpload: true,
          maxImages: 3,
          submitText: '提交反馈',
          feedbackTypes: [
            { label: '建议', value: 'suggestion' },
            { label: '问题反馈', value: 'bug' },
          ],
        },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 53, w: 24, h: 8 },
        children: [],
      },
      {
        id: 'e2e_generic_form',
        type: 'Form',
        props: {
          title: 'E2E 通用上传表单',
          submitText: '提交通用表单',
        },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 62, w: 24, h: 8 },
        children: [
          {
            id: 'e2e_generic_name',
            type: 'FormInput',
            props: {
              name: 'contact_name',
              label: '联系人',
              placeholder: '请输入联系人',
              required: true,
            },
            style: {},
            layout: { x: 0, y: 0, w: 24, h: 2 },
            children: [],
          },
          {
            id: 'e2e_generic_upload',
            type: 'FormImageUpload',
            props: {
              name: 'attachments',
              label: '附件图片',
              required: true,
              maxImages: 2,
            },
            style: {},
            layout: { x: 0, y: 2, w: 24, h: 3 },
            children: [],
          },
        ],
      },
      {
        id: 'e2e_like',
        type: 'LikeButton',
        props: {
          targetType: 'product',
          targetId: productId,
          icon: 'thumb',
          showCount: true,
          initialLiked: false,
          count: 8,
        },
        style: { marginTop: '12px' },
        layout: { x: 0, y: 71, w: 8, h: 2 },
        children: [],
      },
    ],
  };

  await createPublishedPageWithSchema(request, headers, {
    slug,
    name: `E2E Dynamic Page ${now}`,
    pageSchema,
  });
}

async function createPublishedPageWithSchema(
  request: APIRequestContext,
  headers: Record<string, string>,
  options: { slug: string; name: string; pageSchema: Record<string, unknown> },
) {
  const { slug, name, pageSchema } = options;
  const createResponse = await request.post(`${apiBaseURL}/pages`, {
    headers,
    data: {
      name,
      slug,
      terminal_type: 'mobile',
      page_schema: pageSchema,
      navigation: null,
    },
  });
  expect(createResponse.ok()).toBeTruthy();
  const created = (await createResponse.json()) as { id: number };

  const publishResponse = await request.post(`${apiBaseURL}/pages/${created.id}/publish`, { headers });
  expect(publishResponse.ok()).toBeTruthy();

  await expect
    .poll(async () => {
      const response = await request.get(`${apiBaseURL}/pages/published/by-slug/${slug}`);
      return response.ok();
    })
    .toBeTruthy();
}

test('发布页可渲染 DynamicPage 关键组件并完成匿名态加购跳转', async ({ page, request }) => {
  const headers = await adminHeaders(request);
  const product = await pickProduct(request);
  const slug = `e2e-dynamic-${Date.now()}`;

  await createPublishedDynamicPage(request, headers, product.id, slug);

  const pageResponse = page.waitForResponse(
    (response) => response.url().includes(`/api/pages/published/by-slug/${slug}`) && response.ok(),
  );
  await page.goto(`/#/pages/activity/index?slug=${slug}`);
  await pageResponse;

  await expect(page.locator('[data-testid="schema-page"][data-page-slug="' + slug + '"]')).toBeVisible();
  await expect(page.locator('[data-testid="banner-section"][data-node-id="e2e_banner"]')).toBeVisible();
  await expect(page.locator('[data-testid="text-section"][data-node-id="e2e_text"]')).toContainText('动态发布页 E2E 文本');
  await expect(page.locator('[data-testid="tag-section"][data-node-id="e2e_tag"]')).toContainText('E2E 标签');
  await expect(page.locator('[data-testid="scroll-notice-section"][data-node-id="e2e_notice"]')).toBeVisible();
  await expect(page.locator('[data-testid="countdown-section"][data-node-id="e2e_countdown"]')).toBeVisible();
  await expect(page.locator('[data-testid="product-list-section"][data-node-id="e2e_products"]')).toBeVisible();
  await expect(page.locator('[data-testid="product-price-widget"]').first()).toBeVisible();
  await expect(page.locator('[data-testid="product-spec-widget"]').first()).toBeVisible();
  await expect(page.locator('[data-testid="product-reviews-widget"]').first()).toBeVisible();
  await expect(page.locator('[data-testid="review-submit-widget"]').first()).toContainText('请先登录后再提交评价');
  await expect(page.locator('[data-testid="feedback-form-widget"][data-node-id="e2e_feedback"]')).toBeVisible();
  await expect(page.locator('[data-testid="like-button-widget"][data-target-type="product"]').first()).toBeVisible();

  await page.locator('[data-testid="add-to-cart-widget"] .yz-button-primary').click();
  await expect(page).toHaveURL(/#\/pages\/login\/index/);
});

test('活动页可渲染优惠专区与秒杀专区预制模块', async ({ page, request }) => {
  const headers = await adminHeaders(request);
  const product = await pickProduct(request);
  const activeSku = product.skus?.find((item) => item.stock > 0);
  expect(activeSku).toBeTruthy();
  const now = Date.now();
  const slug = `e2e-activity-marketing-${now}`;
  const seckillPrice = Math.max(1, Math.floor(Number(activeSku?.price || product.price || 99) - 12));

  const couponResponse = await request.post(`${apiBaseURL}/marketing/coupon-templates`, {
    headers,
    data: {
      name: `E2E 活动优惠券 ${now}`,
      type: 'discount',
      value: 18,
      min_order_amount: 0,
      valid_days: 7,
      total_quantity: 0,
      per_user_limit: 1,
      goods_scope: 'products',
      scope_detail: { ids: [product.id] },
      description: 'E2E 活动优惠专区测试券',
      enabled: true,
    },
  });
  expect(couponResponse.ok()).toBeTruthy();

  const seckillResponse = await request.post(`${apiBaseURL}/marketing/seckill`, {
    headers,
    data: {
      product_id: product.id,
      sku_id: activeSku!.id,
      seckill_price: seckillPrice,
      stock: 20,
      limit_per_user: 1,
      start_time: new Date(Date.now() - 5 * 60 * 1000).toISOString(),
      end_time: new Date(Date.now() + 2 * 60 * 60 * 1000).toISOString(),
      enabled: true,
    },
  });
  expect(seckillResponse.ok()).toBeTruthy();

  await createPublishedPageWithSchema(request, headers, {
    slug,
    name: `E2E Activity Marketing ${now}`,
    pageSchema: {
      id: `page_${slug}`,
      type: 'Page',
      props: { title: 'E2E 活动营销专区' },
      style: {},
      layout: {},
      children: [
        {
          id: 'e2e_floor_nav',
          type: 'ActivityFloorNav',
          props: {
            title: '活动楼层导航',
            items: [
              { label: '优惠专区', subtitle: '领券立减', targetId: 'e2e_promotion_zone' },
              { label: '秒杀专区', subtitle: '限时直降', targetId: 'e2e_seckill_zone' },
            ],
          },
          style: { marginTop: '12px' },
          layout: { x: 0, y: 0, w: 24, h: 2 },
          children: [],
        },
        {
          id: 'e2e_promotion_zone',
          type: 'PromotionZone',
          props: {
            title: '活动优惠专区',
            subtitle: '自动承接后台指定商品优惠，展示优惠标签、划线价与优惠价。',
            coverImage: 'https://images.unsplash.com/photo-1520607162513-77705c0f0d4a?auto=format&fit=crop&w=1200&q=80',
            moreText: '查看更多优惠商品',
            moreLink: { type: 'page', value: '/goods/list?marketing=promotion' },
            limit: 4,
            columns: 2,
            sort: 'sales',
            badgeDisplay: 'promotion',
            priceDisplay: 'promotion',
            displayStyle: 'card',
          },
          style: { marginTop: '12px', padding: '12px', backgroundColor: '#ffffff', borderRadius: '20px' },
          layout: { x: 0, y: 2, w: 24, h: 8 },
          children: [],
        },
        {
          id: 'e2e_seckill_zone_countdown',
          type: 'CountdownTimer',
          props: { title: '秒杀倒计时', endTime: new Date(Date.now() + 2 * 60 * 60 * 1000).toISOString() },
          style: { marginTop: '12px' },
          layout: { x: 0, y: 10, w: 24, h: 3 },
          children: [],
        },
        {
          id: 'e2e_seckill_zone',
          type: 'SeckillZone',
          props: {
            title: '活动秒杀专区',
            subtitle: '自动聚合后台秒杀活动，商品卡展示秒杀标签、原价和秒杀价。',
            coverImage: 'https://images.unsplash.com/photo-1512436991641-6745cdb1723f?auto=format&fit=crop&w=1200&q=80',
            moreText: '查看更多秒杀商品',
            moreLink: { type: 'page', value: '/goods/list?marketing=seckill' },
            limit: 4,
            columns: 2,
            badgeDisplay: 'seckill',
            priceDisplay: 'seckill',
            displayStyle: 'card',
          },
          style: { marginTop: '12px', padding: '12px', backgroundColor: '#fff7f7', borderRadius: '20px' },
          layout: { x: 0, y: 13, w: 24, h: 8 },
          children: [],
        },
      ],
    },
  });

  const pageResponse = page.waitForResponse(
    (response) => response.url().includes(`/api/pages/published/by-slug/${slug}`) && response.ok(),
  );
  await page.goto(`/#/pages/activity/index?slug=${slug}`);
  await pageResponse;

  const floorNav = page.locator('[data-testid="activity-floor-nav"][data-node-id="e2e_floor_nav"]');
  const promotionZone = page.locator('[data-testid="promotion-zone-section"][data-node-id="e2e_promotion_zone"]');
  const seckillZone = page.locator('[data-testid="seckill-zone-section"][data-node-id="e2e_seckill_zone"]');
  await expect(floorNav).toBeVisible();
  await expect(floorNav).toContainText('优惠专区');
  await expect(floorNav).toContainText('秒杀专区');
  await expect(promotionZone).toBeVisible();
  await expect(seckillZone).toBeVisible();
  await expect(promotionZone).toContainText('查看更多优惠商品');
  await expect(seckillZone).toContainText('查看更多秒杀商品');
  await expect(promotionZone.locator('.product-badge.is-promotion').first()).toBeVisible();
  await expect(promotionZone).toContainText('优惠价');
  await expect(promotionZone.locator('.product-market').first()).toBeVisible();
  await expect(seckillZone.locator('.product-badge.is-seckill').first()).toBeVisible();
  await expect(seckillZone).toContainText('秒杀价');
  await expect(seckillZone.locator('.product-market').first()).toBeVisible();
});

test('登录态发布页可真实提交评价与反馈表单', async ({ page, request }) => {
  const adminAuthHeaders = await adminHeaders(request);
  const phone = `188${String(Date.now()).slice(-8)}`;
  const token = await loginOrRegister(request, phone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  const profile = await getProfile(request, authHeaders);
  const product = await pickProduct(request);
  const address = await ensureDefaultAddress(request, authHeaders, phone);
  const slug = `e2e-dynamic-auth-${Date.now()}`;
  const reviewContent = `E2E 登录态评价 ${Date.now()}`;
  const feedbackContent = `E2E 登录态反馈 ${Date.now()}`;
  await createPaidReviewableOrder(request, authHeaders, product, address.id);
  await createPublishedDynamicPage(request, adminAuthHeaders, product.id, slug);
  await seedLoggedInSession(page, token, profile);

  const pageResponse = page.waitForResponse(
    (response) => response.url().includes(`/api/pages/published/by-slug/${slug}`) && response.ok(),
  );
  await page.goto(`/#/pages/activity/index?slug=${slug}`);
  await pageResponse;
  await installImageUploadBridge(page);

  await expect(page.locator(`[data-testid="schema-page"][data-page-slug="${slug}"]`)).toBeVisible();
  await expect(page.locator('[data-testid="review-submit-widget"]')).not.toContainText('请先登录后再提交评价');
  await page.locator('[data-testid="review-content-input"] textarea').fill(reviewContent);

  const reviewSubmitResponse = page.waitForResponse((response) => response.url().includes('/api/store/reviews') && response.request().method() === 'POST');
  await page.locator('[data-testid="review-submit-button"]').click();
  const reviewResponse = await reviewSubmitResponse;
  expect(reviewResponse.ok()).toBeTruthy();
  const reviewResponsePayload = (await reviewResponse.json()) as { images: string[] };
  expect(Array.isArray(reviewResponsePayload.images)).toBeTruthy();
  await expect(page).toHaveURL(new RegExp(`#\\/pages\\/activity\\/index\\?slug=${slug}`));
  await expect(page.locator(`[data-testid="schema-page"][data-page-slug="${slug}"]`)).toBeVisible();

  await expect
    .poll(async () => {
      const permissionResponse = await request.get(`${apiBaseURL}/store/products/${product.id}/review-permission`, { headers: authHeaders });
      const payload = (await permissionResponse.json()) as { pending_items: Array<{ order_id: number }> };
      return payload.pending_items.length;
    })
    .toBe(0);

  await expect
    .poll(async () => {
      const reviewsResponse = await request.get(`${apiBaseURL}/store/products/${product.id}/reviews?page=1&page_size=10&sort_by=latest`, { headers: authHeaders });
      const payload = (await reviewsResponse.json()) as { items: Array<{ content: string }> };
      return payload.items.find((item) => item.content === reviewContent)?.content || '';
    })
    .toBe(reviewContent);

  await page.locator('[data-testid="feedback-content-input"] textarea').fill(feedbackContent);
  await page.locator('[data-testid="feedback-contact-input"] input').fill(phone);
  await page.locator('[data-testid="feedback-type-chip"][data-type-value="bug"]').click();

  const feedbackSubmitResponse = page.waitForResponse((response) => response.url().includes('/api/store/feedbacks') && response.request().method() === 'POST');
  await page.locator('[data-testid="feedback-submit-button"]').click();
  const feedbackResponse = await feedbackSubmitResponse;
  expect(feedbackResponse.ok()).toBeTruthy();
  const feedbackPayload = (await feedbackResponse.json()) as { content: string; type: string; contact?: string; images: string[] };
  expect(feedbackPayload.content).toBe(feedbackContent);
  expect(feedbackPayload.type).toBe('bug');
  expect(Array.isArray(feedbackPayload.images)).toBeTruthy();

  await expect
    .poll(async () => {
      const adminFeedbackResponse = await request.get(`${apiBaseURL}/feedbacks?page=1&page_size=20&keyword=${encodeURIComponent(feedbackContent)}`, {
        headers: adminAuthHeaders,
      });
      const payload = (await adminFeedbackResponse.json()) as {
        items: Array<{ content: string; contact?: string | null; type: string; images: string[] }>;
      };
      const target = payload.items.find((item) => item.content === feedbackContent);
      if (!target) {
        return '';
      }
      return `${target.contact || ''}|${target.type}`;
    })
    .toBe(`${phone}|bug`);

});

test('个人资料与地址编辑页可通过动态业务组件真实保存', async ({ page, request }) => {
  const phone = `188${String(Date.now()).slice(-8)}`;
  const token = await loginOrRegister(request, phone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  const profile = await getProfile(request, authHeaders);
  const address = await ensureDefaultAddress(request, authHeaders, phone);
  const nextPhone = `189${String(Date.now()).slice(-8)}`;
  const nextNickname = `动态会员${Date.now().toString().slice(-6)}`;
  const nextContact = `收货人${Date.now().toString().slice(-4)}`;
  const nextDetail = `创新路 ${Date.now().toString().slice(-4)} 号 ${Math.floor(Math.random() * 90) + 10} 室`;

  await seedLoggedInSession(page, token, profile);

  await page.goto('/#/pages/user/profile');
  await expect(page.locator('[data-testid="schema-profile-editor"]')).toBeVisible();
  await page.locator('[data-testid="profile-nickname-input"] input').fill(nextNickname);
  await page.locator('[data-testid="profile-phone-input"] input').fill(nextPhone);
  const profileSaveResponse = page.waitForResponse(
    (response) => response.url().includes('/api/user/profile') && response.request().method() === 'PATCH',
  );
  await page.locator('[data-testid="profile-save-button"]').click();
  const profileResponse = await profileSaveResponse;
  expect(profileResponse.ok()).toBeTruthy();

  await expect
    .poll(async () => {
      const latestProfile = await getProfile(request, authHeaders);
      return `${latestProfile.username}|${latestProfile.phone || ''}`;
    })
    .toBe(`${nextNickname}|${nextPhone}`);

  await page.goto(`/#/pages/user/address/edit?id=${address.id}`);
  await expect(page.locator('[data-testid="schema-address-editor"]')).toBeVisible();
  await page.locator('[data-testid="address-contact-input"] input').fill(nextContact);
  await page.locator('[data-testid="address-phone-input"] input').fill(nextPhone);
  await page.locator('[data-testid="address-detail-input"] textarea').fill(nextDetail);
  const addressSaveResponse = page.waitForResponse(
    (response) => response.url().includes(`/api/user/address/${address.id}`) && response.request().method() === 'PUT',
  );
  await page.locator('[data-testid="address-save-button"]').click();
  const addressResponse = await addressSaveResponse;
  expect(addressResponse.ok()).toBeTruthy();

  await expect
    .poll(async () => {
      const defaultResponse = await request.get(`${apiBaseURL}/user/address/default`, { headers: authHeaders });
      if (!defaultResponse.ok()) {
        return '';
      }
      const payload = (await defaultResponse.json()) as { code: number; data: UserAddress | null };
      const latestAddress = payload.data;
      if (!latestAddress) {
        return '';
      }
      return `${latestAddress.id}|${latestAddress.contact || ''}|${latestAddress.phone}|${latestAddress.detail}`;
    })
    .toBe(`${address.id}|${nextContact}|${nextPhone}|${nextDetail}`);
});

test('评价提交页可通过动态业务组件完成真实评价', async ({ page, request }) => {
  const phone = `188${String(Date.now()).slice(-8)}`;
  const token = await loginOrRegister(request, phone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  const profile = await getProfile(request, authHeaders);
  const product = await pickProduct(request);
  const address = await ensureDefaultAddress(request, authHeaders, phone);
  const order = await createPaidReviewableOrder(request, authHeaders, product, address.id);
  const reviewContent = `动态评价页 ${Date.now()}`;

  await seedLoggedInSession(page, token, profile);
  await page.goto(`/#/pages/review/submit?product_id=${product.id}&order_item_id=${order.items[0].id}`);
  await installImageUploadBridge(page);

  await expect(page.locator('[data-testid="review-submit-core-widget"]')).toBeVisible();
  await page.locator('[data-testid="review-content-input"] textarea').fill(reviewContent);

  const reviewSubmitResponse = page.waitForResponse(
    (response) => response.url().includes('/api/store/reviews') && response.request().method() === 'POST',
  );
  await page.locator('[data-testid="review-submit-button"]').click();
  const reviewResponse = await reviewSubmitResponse;
  expect(reviewResponse.ok()).toBeTruthy();

  await expect(page).toHaveURL(/#\/pages\/order\/list/);
  await expect
    .poll(async () => {
      const permissionResponse = await request.get(`${apiBaseURL}/store/products/${product.id}/review-permission`, { headers: authHeaders });
      const payload = (await permissionResponse.json()) as { pending_items: Array<{ order_item_id: number }> };
      return payload.pending_items.some((item) => item.order_item_id === order.items[0].id);
    })
    .toBeFalsy();

  await expect
    .poll(async () => {
      const reviewsResponse = await request.get(`${apiBaseURL}/store/products/${product.id}/reviews?page=1&page_size=10&sort_by=latest`, { headers: authHeaders });
      if (!reviewsResponse.ok()) {
        return '';
      }
      const payload = (await reviewsResponse.json()) as { items: Array<{ content: string }> };
      return payload.items.find((item) => item.content === reviewContent)?.content || '';
    })
    .toBe(reviewContent);
});

test('售后申请详情寄件页可通过动态业务组件完成完整链路', async ({ page, request }) => {
  const adminAuthHeaders = await adminHeaders(request);
  const phone = `188${String(Date.now()).slice(-8)}`;
  const token = await loginOrRegister(request, phone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  const profile = await getProfile(request, authHeaders);
  const product = await pickProduct(request);
  const address = await ensureDefaultAddress(request, authHeaders, phone);
  const order = await createPaidOrder(request, authHeaders, product, address.id);
  const orderItemId = order.items[0]?.id;
  const afterSaleDescription = `动态售后申请 ${Date.now()}`;
  const warehouseMeta = await getAdminAfterSaleMeta(request, adminAuthHeaders);
  let targetType: 'return_refund' | 'exchange' | 'repair' | null = null;

  expect(orderItemId).toBeTruthy();
  await seedLoggedInSession(page, token, profile);
  await page.goto(`/#/pages/after-sale/apply?order_id=${order.id}&order_item_id=${orderItemId}`);
  await installImageUploadBridge(page);

  await expect(page.locator('[data-testid="schema-after-sale-apply"]')).toBeVisible();
  for (const candidate of ['return_refund', 'exchange', 'repair'] as const) {
    const chip = page.locator(`[data-testid="after-sale-apply-type-${candidate}"]`);
    if (await chip.count()) {
      await chip.first().click();
      targetType = candidate;
      break;
    }
  }
  expect(targetType).not.toBeNull();
  await page.locator('[data-testid="after-sale-apply-description"] textarea').fill(afterSaleDescription);
  await page.locator('[data-testid="after-sale-apply-refund-input"] input').fill('1.00');

  const afterSaleCreateResponse = page.waitForResponse(
    (response) => response.url().includes('/api/after-sales') && response.request().method() === 'POST',
  );
  await page.locator('[data-testid="after-sale-apply-submit"]').click();
  const afterSaleResponse = await afterSaleCreateResponse;
  expect(afterSaleResponse.ok()).toBeTruthy();
  const createdAfterSale = (await afterSaleResponse.json()) as AfterSaleDetail;

  await expect(page).toHaveURL(new RegExp(`#\\/pages\\/after-sale\\/detail\\?id=${createdAfterSale.id}`));
  await expect(page.locator('[data-testid="schema-after-sale-detail"]')).toBeVisible();
  let currentStatus = createdAfterSale.status;
  await expect
    .poll(async () => {
      const detailResponse = await request.get(`${apiBaseURL}/after-sales/${createdAfterSale.id}`, { headers: authHeaders });
      if (!detailResponse.ok()) {
        return '';
      }
      const payload = (await detailResponse.json()) as AfterSaleDetail;
      currentStatus = payload.status;
      return payload.status;
    })
    .toMatch(/^(applied|approved|wait_return)$/);

  if (currentStatus !== 'wait_return') {
    const auditPayload: Record<string, unknown> = {
      approved: true,
      handler_note: 'E2E 审核通过，进入退货寄件',
    };
    if (warehouseMeta.warehouses[0]?.id) {
      auditPayload.return_warehouse_id = warehouseMeta.warehouses[0].id;
    }
    const auditResponse = await request.put(`${apiBaseURL}/admin/after-sales/${createdAfterSale.id}/audit`, {
      headers: {
        ...adminAuthHeaders,
        'X-Idempotency-Key': `e2e-admin-after-sale-audit-${createdAfterSale.id}`,
      },
      data: auditPayload,
    });
    expect(auditResponse.ok()).toBeTruthy();

    await expect
      .poll(async () => {
        const detailResponse = await request.get(`${apiBaseURL}/after-sales/${createdAfterSale.id}`, { headers: authHeaders });
        if (!detailResponse.ok()) {
          return '';
        }
        const payload = (await detailResponse.json()) as AfterSaleDetail;
        currentStatus = payload.status;
        return payload.status;
      })
      .toBe('wait_return');
  }

  await page.goto(`/#/pages/after-sale/detail?id=${createdAfterSale.id}`);
  await expect(page.locator('[data-testid="schema-after-sale-detail"]')).toBeVisible();
  await expect(page.locator('[data-testid="after-sale-detail-status"]')).toContainText('待退货');
  await expect(page.locator('[data-testid="after-sale-go-return-ship"]')).toBeVisible();
  await page.locator('[data-testid="after-sale-go-return-ship"]').click();

  await expect(page).toHaveURL(new RegExp(`#\\/pages\\/after-sale\\/return-ship\\?id=${createdAfterSale.id}`));
  await expect(page.locator('[data-testid="schema-return-shipment-form"]')).toBeVisible();
  await page.locator('[data-testid="return-ship-company-input"] input').fill('顺丰速运');
  const validateWaybillResponse = page.waitForResponse(
    (response) => response.url().includes('/api/after-sales/logistics/validate') && response.request().method() === 'POST',
  );
  await page.locator('[data-testid="return-ship-waybill-input"] input').fill('SF123456OK');
  const validationResponse = await validateWaybillResponse;
  expect(validationResponse.ok()).toBeTruthy();

  const returnShipSubmitResponse = page.waitForResponse(
    (response) => response.url().includes(`/api/after-sales/${createdAfterSale.id}/return-ship`) && response.request().method() === 'PUT',
  );
  await page.locator('[data-testid="return-ship-submit"]').click();
  const returnShipResponse = await returnShipSubmitResponse;
  expect(returnShipResponse.ok()).toBeTruthy();

  await expect(page).toHaveURL(new RegExp(`#\\/pages\\/after-sale\\/detail\\?id=${createdAfterSale.id}`));
  await expect
    .poll(async () => {
      const detailResponse = await request.get(`${apiBaseURL}/after-sales/${createdAfterSale.id}`, { headers: authHeaders });
      if (!detailResponse.ok()) {
        return '';
      }
      const payload = (await detailResponse.json()) as AfterSaleDetail;
      return `${payload.status}|${payload.return_tracking_no || ''}`;
    })
    .toMatch(/^(returned|finished)\|SF123456OK$/);
  await expect(page.locator('[data-testid="after-sale-detail-status"]')).toContainText(/已寄回|已完成/);
});

test('通用表单必填未填写时显示错误并阻止提交', async ({ page, request }) => {
  const headers = await adminHeaders(request);
  const product = await pickProduct(request);
  const slug = `e2e-dynamic-validate-${Date.now()}`;
  let formSubmissionRequested = false;

  await createPublishedDynamicPage(request, headers, product.id, slug);

  page.on('request', (pendingRequest) => {
    if (pendingRequest.url().includes('/api/form-submissions') && pendingRequest.method() === 'POST') {
      formSubmissionRequested = true;
    }
  });

  const pageResponse = page.waitForResponse(
    (response) => response.url().includes(`/api/pages/published/by-slug/${slug}`) && response.ok(),
  );
  await page.goto(`/#/pages/activity/index?slug=${slug}`);
  await pageResponse;

  await expect(page.locator(`[data-testid="schema-page"][data-page-slug="${slug}"]`)).toBeVisible();
  const genericForm = page.locator('[data-testid="generic-form"][data-node-id="e2e_generic_form"]');
  await expect(genericForm).toBeVisible();

  await genericForm.locator('[data-testid="generic-form-submit"]').click();

  await expect(genericForm.locator('[data-testid="generic-form-error"]')).toContainText('请完善必填项');
  await expect(genericForm.locator('[data-testid="generic-form-success"]')).toHaveCount(0);
  await page.waitForTimeout(500);
  expect(formSubmissionRequested).toBeFalsy();
});

test.fixme('通用表单校验失败后补齐字段可恢复并成功提交', async ({ page, request }) => {
  const adminAuthHeaders = await adminHeaders(request);
  const phone = `188${String(Date.now()).slice(-8)}`;
  const token = await loginOrRegister(request, phone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  const profile = await getProfile(request, authHeaders);
  const product = await pickProduct(request);
  const slug = `e2e-dynamic-recovery-${Date.now()}`;
  const genericFormContact = `E2E 恢复联系人 ${Date.now()}`;

  await createPublishedDynamicPage(request, adminAuthHeaders, product.id, slug);
  await seedLoggedInSession(page, token, profile);

  const pageResponse = page.waitForResponse(
    (response) => response.url().includes(`/api/pages/published/by-slug/${slug}`) && response.ok(),
  );
  await page.goto(`/#/pages/activity/index?slug=${slug}`);
  await pageResponse;
  await installImageUploadBridge(page);

  await expect(page.locator(`[data-testid="schema-page"][data-page-slug="${slug}"]`)).toBeVisible();
  const genericForm = page.locator('[data-testid="generic-form"][data-node-id="e2e_generic_form"]');
  await expect(genericForm).toBeVisible();

  await genericForm.locator('[data-testid="generic-form-submit"]').click();
  await expect(genericForm.locator('[data-testid="generic-form-error"]')).toContainText('请完善必填项');

  await genericForm.locator('[data-testid="generic-form-input"] input').fill(genericFormContact);
  await waitForE2EFormImageSetter(page, 'e2e_generic_upload');
  const genericUploadUrl = `/uploads/feedback/e2e-recovery-${Date.now()}.png`;
  await setE2EFormImages(page, 'e2e_generic_upload', [genericUploadUrl]);
  await expect(genericForm.locator('[data-testid="generic-form-upload-grid"] .upload-image')).toHaveCount(1);

  const genericFormSubmitResponse = page.waitForResponse(
    (response) => response.url().includes('/api/form-submissions') && response.request().method() === 'POST',
  );
  await genericForm.locator('[data-testid="generic-form-submit"]').click();
  const genericFormResponse = await genericFormSubmitResponse;
  expect(genericFormResponse.ok()).toBeTruthy();
  const genericFormPayload = (await genericFormResponse.json()) as {
    page_slug: string | null;
    form_id: string | null;
    form_title: string | null;
    data: { contact_name?: string; attachments?: string[] };
  };
  expect(genericFormPayload.page_slug).toBe(slug);
  expect(genericFormPayload.form_id).toBe('e2e_generic_form');
  expect(genericFormPayload.form_title).toBe('E2E 通用上传表单');
  expect(genericFormPayload.data.contact_name).toBe(genericFormContact);
  expect(genericFormPayload.data.attachments?.length).toBe(1);
  expect(genericFormPayload.data.attachments?.[0]).toContain('/uploads/feedback/');
  await expect(genericForm.locator('[data-testid="generic-form-error"]')).toHaveCount(0);
  await expect(genericForm.locator('[data-testid="generic-form-field-error"]')).toHaveCount(0);
  await expect(genericForm.locator('[data-testid="generic-form-success"]')).toContainText('提交成功');
});

test.fixme('通用 FormImageUpload 支持多图上传删除重传并保持顺序', async ({ page, request }) => {
  const adminAuthHeaders = await adminHeaders(request);
  const phone = `188${String(Date.now()).slice(-8)}`;
  const token = await loginOrRegister(request, phone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  const profile = await getProfile(request, authHeaders);
  const product = await pickProduct(request);
  const slug = `e2e-dynamic-multi-upload-${Date.now()}`;
  const genericFormContact = `E2E 多图联系人 ${Date.now()}`;

  await createPublishedDynamicPage(request, adminAuthHeaders, product.id, slug);
  await seedLoggedInSession(page, token, profile);

  const pageResponse = page.waitForResponse(
    (response) => response.url().includes(`/api/pages/published/by-slug/${slug}`) && response.ok(),
  );
  await page.goto(`/#/pages/activity/index?slug=${slug}`);
  await pageResponse;
  await installImageUploadBridge(page);

  const genericForm = page.locator('[data-testid="generic-form"][data-node-id="e2e_generic_form"]');
  const uploadTrigger = genericForm.locator('[data-testid="generic-form-upload-trigger"]');
  const uploadItems = genericForm.locator('[data-testid="generic-form-upload-item"]');
  const uploadImages = genericForm.locator('[data-testid="generic-form-upload-item"] .upload-image');
  const uploadRemoves = genericForm.locator('[data-testid="generic-form-upload-remove"]');

  await expect(genericForm).toBeVisible();
  await genericForm.locator('[data-testid="generic-form-submit"]').click();
  await expect(genericForm.locator('[data-testid="generic-form-error"]')).toContainText('请完善必填项');

  await genericForm.locator('[data-testid="generic-form-input"] input').fill(genericFormContact);
  await installImageUploadBridge(page);
  await waitForE2EFormImageSetter(page, 'e2e_generic_upload');
  const firstImageUrl = `/uploads/feedback/e2e-multi-${Date.now()}-1.png`;
  const secondImageUrl = `/uploads/feedback/e2e-multi-${Date.now()}-2.png`;
  const thirdImageUrl = `/uploads/feedback/e2e-multi-${Date.now()}-3.png`;
  await setE2EFormImages(page, 'e2e_generic_upload', [firstImageUrl, secondImageUrl]);

  await expect(uploadItems).toHaveCount(2);
  await expect(uploadTrigger).toHaveCount(0);
  expect(await uploadImages.nth(0).getAttribute('src')).toContain(firstImageUrl);
  expect(await uploadImages.nth(1).getAttribute('src')).toContain(secondImageUrl);

  await uploadRemoves.nth(0).click();
  await expect(uploadItems).toHaveCount(1);
  await expect(uploadTrigger).toHaveCount(1);
  expect(await uploadImages.nth(0).getAttribute('src')).toContain(secondImageUrl);

  await setE2EFormImages(page, 'e2e_generic_upload', [secondImageUrl, thirdImageUrl]);

  await expect(uploadItems).toHaveCount(2);
  await expect(uploadTrigger).toHaveCount(0);
  expect(await uploadImages.nth(0).getAttribute('src')).toContain(secondImageUrl);
  expect(await uploadImages.nth(1).getAttribute('src')).toContain(thirdImageUrl);

  const genericFormSubmitResponse = page.waitForResponse(
    (response) => response.url().includes('/api/form-submissions') && response.request().method() === 'POST',
  );
  await genericForm.locator('[data-testid="generic-form-submit"]').click();
  const genericFormResponse = await genericFormSubmitResponse;
  expect(genericFormResponse.ok()).toBeTruthy();
  const genericFormPayload = (await genericFormResponse.json()) as {
    page_slug: string | null;
    form_id: string | null;
    data: { contact_name?: string; attachments?: string[] };
  };
  expect(genericFormPayload.page_slug).toBe(slug);
  expect(genericFormPayload.form_id).toBe('e2e_generic_form');
  expect(genericFormPayload.data.contact_name).toBe(genericFormContact);
  expect(genericFormPayload.data.attachments).toEqual([secondImageUrl, thirdImageUrl]);
  await expect(genericForm.locator('[data-testid="generic-form-success"]')).toContainText('提交成功');
});

test.fixme('通用 FormImageUpload 预览与删除最后一张后可重传恢复', async ({ page, request }) => {
  const adminAuthHeaders = await adminHeaders(request);
  const phone = `188${String(Date.now()).slice(-8)}`;
  const token = await loginOrRegister(request, phone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  const profile = await getProfile(request, authHeaders);
  const product = await pickProduct(request);
  const slug = `e2e-dynamic-preview-delete-${Date.now()}`;
  const genericFormContact = `E2E 预览联系人 ${Date.now()}`;

  await createPublishedDynamicPage(request, adminAuthHeaders, product.id, slug);
  await seedLoggedInSession(page, token, profile);

  const pageResponse = page.waitForResponse(
    (response) => response.url().includes(`/api/pages/published/by-slug/${slug}`) && response.ok(),
  );
  await page.goto(`/#/pages/activity/index?slug=${slug}`);
  await pageResponse;
  await installImageUploadBridge(page);

  const genericForm = page.locator('[data-testid="generic-form"][data-node-id="e2e_generic_form"]');
  const uploadTrigger = genericForm.locator('[data-testid="generic-form-upload-trigger"]');
  const uploadItems = genericForm.locator('[data-testid="generic-form-upload-item"]');
  const uploadImages = genericForm.locator('[data-testid="generic-form-upload-image"]');
  const uploadRemoves = genericForm.locator('[data-testid="generic-form-upload-remove"]');

  await expect(genericForm).toBeVisible();
  await genericForm.locator('[data-testid="generic-form-submit"]').click();
  await expect(genericForm.locator('[data-testid="generic-form-error"]')).toContainText('请完善必填项');

  await genericForm.locator('[data-testid="generic-form-input"] input').fill(genericFormContact);
  await installImageUploadBridge(page);
  await waitForE2EFormImageSetter(page, 'e2e_generic_upload');
  const firstImageUrl = `/uploads/feedback/e2e-preview-${Date.now()}-1.png`;
  const secondImageUrl = `/uploads/feedback/e2e-preview-${Date.now()}-2.png`;
  const thirdImageUrl = `/uploads/feedback/e2e-preview-${Date.now()}-3.png`;
  await setE2EFormImages(page, 'e2e_generic_upload', [firstImageUrl, secondImageUrl]);

  await expect(uploadItems).toHaveCount(2);
  await uploadImages.nth(1).click();
  const previewState = await readPreviewState(page);
  expect(previewState.callCount).toBeGreaterThan(0);
  expect(previewState.urls).toEqual([firstImageUrl, secondImageUrl]);
  expect(previewState.current).toBe(secondImageUrl);
  await expect(uploadItems).toHaveCount(2);
  await expect(genericForm.locator('[data-testid="generic-form-field-error"][data-field-name="attachments"]')).toHaveCount(0);

  await uploadRemoves.nth(1).click();
  await expect(uploadItems).toHaveCount(1);
  expect(await uploadImages.nth(0).getAttribute('src')).toContain(firstImageUrl);
  await uploadRemoves.nth(0).click();
  await expect(uploadItems).toHaveCount(0);
  await expect(uploadTrigger).toHaveCount(1);

  await genericForm.locator('[data-testid="generic-form-submit"]').click();
  await expect(genericForm.locator('[data-testid="generic-form-error"]')).toContainText('请完善必填项');

  await setE2EFormImages(page, 'e2e_generic_upload', [thirdImageUrl]);
  await expect(uploadItems).toHaveCount(1);

  const genericFormSubmitResponse = page.waitForResponse(
    (response) => response.url().includes('/api/form-submissions') && response.request().method() === 'POST',
  );
  await genericForm.locator('[data-testid="generic-form-submit"]').click();
  const genericFormResponse = await genericFormSubmitResponse;
  expect(genericFormResponse.ok()).toBeTruthy();
  const genericFormPayload = (await genericFormResponse.json()) as {
    page_slug: string | null;
    form_id: string | null;
    data: { contact_name?: string; attachments?: string[] };
  };
  expect(genericFormPayload.page_slug).toBe(slug);
  expect(genericFormPayload.form_id).toBe('e2e_generic_form');
  expect(genericFormPayload.data.contact_name).toBe(genericFormContact);
  expect(genericFormPayload.data.attachments).toEqual([thirdImageUrl]);
  await expect(genericForm.locator('[data-testid="generic-form-error"]')).toHaveCount(0);
  await expect(genericForm.locator('[data-testid="generic-form-success"]')).toContainText('提交成功');
});
