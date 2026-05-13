import { expect, test, type APIRequestContext, type Page } from '@playwright/test';

type TokenResponse = {
  access_token: string;
};

type ProductListItem = {
  id: number;
  stock: number;
  cover_image?: string | null;
};

type ProductDetail = {
  id: number;
  stock: number;
  cover_image?: string | null;
  skus?: Array<{ id: number; stock: number }>;
};

type UserAddress = {
  id: number;
  phone: string;
  province: string;
  city: string;
  district: string;
  detail: string;
};

type PreviewState = {
  callCount: number;
  urls: string[];
  current: string;
};

const apiBaseURL = process.env.PLAYWRIGHT_API_BASE_URL || 'http://localhost:8000/api';
const demoPhone = process.env.PLAYWRIGHT_E2E_PHONE || '18800000001';
const demoPassword = 'Phone@12345';

async function loginOrRegister(request: APIRequestContext, phone: string): Promise<string> {
  const email = `${phone}@demo.store`;
  const username = `u${phone}`;

  const loginResponse = await request.post(`${apiBaseURL}/auth/login`, {
    data: { username: email, password: demoPassword },
  });
  if (loginResponse.ok()) {
    return ((await loginResponse.json()) as TokenResponse).access_token;
  }

  const registerResponse = await request.post(`${apiBaseURL}/auth/register`, {
    data: { username, email, phone, password: demoPassword },
  });
  expect(registerResponse.ok()).toBeTruthy();

  const retryLoginResponse = await request.post(`${apiBaseURL}/auth/login`, {
    data: { username: email, password: demoPassword },
  });
  expect(retryLoginResponse.ok()).toBeTruthy();
  return ((await retryLoginResponse.json()) as TokenResponse).access_token;
}

async function pickProduct(request: APIRequestContext): Promise<ProductDetail> {
  const listResponse = await request.get(`${apiBaseURL}/products?page=1&page_size=20&status=active`);
  expect(listResponse.ok()).toBeTruthy();
  const listPayload = (await listResponse.json()) as { items: ProductListItem[] };
  const candidate = listPayload.items.find((item) => item.stock > 0 && item.cover_image) || listPayload.items.find((item) => item.stock > 0);
  expect(candidate, 'Expected at least one active product with stock').toBeTruthy();

  const detailResponse = await request.get(`${apiBaseURL}/products/${candidate!.id}`);
  expect(detailResponse.ok()).toBeTruthy();
  const detail = (await detailResponse.json()) as ProductDetail;
  expect(detail.skus?.some((item) => item.stock > 0), 'Expected selected product to have at least one in-stock SKU').toBeTruthy();
  return detail;
}

async function ensureDefaultAddress(request: APIRequestContext, authHeaders: Record<string, string>) {
  const defaultResponse = await request.get(`${apiBaseURL}/user/address/default`, { headers: authHeaders });
  expect(defaultResponse.ok()).toBeTruthy();
  const payload = (await defaultResponse.json()) as { code: number; data: UserAddress | null };
  const current = payload.data;
  if (!current) {
    const createResponse = await request.post(`${apiBaseURL}/user/address`, {
      headers: authHeaders,
      data: {
        contact: '演示会员',
        phone: demoPhone,
        province: '浙江省',
        city: '杭州市',
        district: '滨江区',
        detail: '网商路 699 号',
        is_default: true,
      },
    });
    expect(createResponse.ok()).toBeTruthy();
    return;
  }
  const hasValue = (value?: string | null) => Boolean(value?.trim());
  if (!hasValue(current.phone) || !hasValue(current.province) || !hasValue(current.city) || !hasValue(current.district) || !hasValue(current.detail)) {
    const updateResponse = await request.put(`${apiBaseURL}/user/address/${current.id}`, {
      headers: authHeaders,
      data: {
        phone: hasValue(current.phone) ? current.phone : demoPhone,
        province: hasValue(current.province) ? current.province : '浙江省',
        city: hasValue(current.city) ? current.city : '杭州市',
        district: hasValue(current.district) ? current.district : '滨江区',
        detail: hasValue(current.detail) ? current.detail : '网商路 699 号',
        is_default: true,
      },
    });
    expect(updateResponse.ok()).toBeTruthy();
  }
}

async function installPreviewObserver(page: Page) {
  await page.evaluate(async () => {
    const patchUni = () => {
      const uniRef = (window as any).uni;
      if (!uniRef || uniRef.__e2ePreviewObserverInstalled) {
        return Boolean(uniRef?.__e2ePreviewObserverInstalled);
      }
      const originalPreviewImage = uniRef.previewImage?.bind(uniRef);
      (window as any).__e2ePreviewState = { callCount: 0, urls: [], current: '' };
      uniRef.previewImage = (options: Record<string, unknown> = {}) => {
        (window as any).__e2ePreviewState = {
          callCount: Number((window as any).__e2ePreviewState?.callCount || 0) + 1,
          urls: Array.isArray(options.urls) ? options.urls.map((item: unknown) => String(item)) : [],
          current: options.current ? String(options.current) : '',
        };
        return originalPreviewImage ? originalPreviewImage(options) : { errMsg: 'previewImage:ok' };
      };
      uniRef.__e2ePreviewObserverInstalled = true;
      return true;
    };

    if (patchUni()) {
      return;
    }

    await new Promise<void>((resolve, reject) => {
      const startedAt = Date.now();
      const timer = window.setInterval(() => {
        if (patchUni()) {
          window.clearInterval(timer);
          resolve();
          return;
        }
        if (Date.now() - startedAt > 5_000) {
          window.clearInterval(timer);
          reject(new Error('Timed out waiting for uni.previewImage'));
        }
      }, 50);
    });
  });
}

async function readPreviewState(page: Page): Promise<PreviewState> {
  return page.evaluate(
    () =>
      ((window as any).__e2ePreviewState || {
        callCount: 0,
        urls: [],
        current: '',
      }) as PreviewState,
  );
}

test('商品列表点击商品图直接跳转详情且不触发图片预览', async ({ page }) => {
  const listRequest = page.waitForResponse(
    (response) => response.url().includes('/api/products?page=1&page_size=20&status=active') && response.ok(),
  );
  await page.goto('/#/pages/goods/list');
  await listRequest;
  await expect(page.locator('[data-testid="goods-list-page"]')).toBeVisible();
  await installPreviewObserver(page);

  const productCard = page.locator('[data-testid="goods-list-card"]').first();
  await expect(productCard).toBeVisible();
  const productId = await productCard.getAttribute('data-product-id');
  expect(productId).toBeTruthy();

  await Promise.all([
    page.waitForURL(new RegExp(`#\\/pages\\/goods\\/detail\\?id=${productId}`)),
    productCard.locator('[data-testid="goods-list-image"]').click(),
  ]);

  await expect(page.locator('[data-testid="goods-detail-content"]')).toBeVisible();
  expect((await readPreviewState(page)).callCount).toBe(0);

  await page.locator('[data-testid="goods-detail-image"]').first().click();
  await expect(page.locator('[data-testid="goods-detail-content"]')).toBeVisible();
  expect((await readPreviewState(page)).callCount).toBe(0);
});

test('登录后完成加购到下单链路', async ({ page, request }) => {
  const accessToken = await loginOrRegister(request, demoPhone);
  const product = await pickProduct(request);
  const authHeaders = { Authorization: `Bearer ${accessToken}` };

  await ensureDefaultAddress(request, authHeaders);
  await request.post(`${apiBaseURL}/cart/clear`, { headers: authHeaders });

  const productRequest = page.waitForResponse((response) => response.url().includes(`/api/products/${product.id}`) && response.ok());
  const imageRequest =
    product.cover_image && product.cover_image.startsWith('/uploads/')
      ? page.waitForResponse((response) => response.url().includes(product.cover_image!) && response.ok())
      : Promise.resolve(null);

  await page.goto(`/#/pages/goods/detail?id=${product.id}`);
  await productRequest;
  await imageRequest;

  await expect(page.locator('[data-testid="goods-detail-content"]')).toBeVisible();

  await page.locator('[data-testid="add-to-cart"]').click();
  await expect(page).toHaveURL(new RegExp('#/pages/login/index'));

  await page.locator('[data-testid="login-phone-input"] input').fill(demoPhone);
  await Promise.all([
    page.waitForURL(new RegExp(`#\\/pages\\/goods\\/detail\\?id=${product.id}`)),
    page.locator('[data-testid="login-submit"]').click(),
  ]);

  await expect(page.locator('[data-testid="goods-detail-content"]')).toBeVisible();

  await page.locator('[data-testid="add-to-cart"]').click();
  await expect(page.locator('[data-testid="sku-confirm"]')).toBeVisible();
  await page.locator('[data-testid="sku-confirm"]').click();
  await expect.poll(async () => {
    const cartResponse = await request.get(`${apiBaseURL}/cart`, { headers: authHeaders });
    const cartItems = (await cartResponse.json()) as Array<{ id: number }>;
    return cartItems.length;
  }).toBeGreaterThan(0);

  const cartRequest = page.waitForResponse((response) => response.url().includes('/api/cart') && response.ok());
  await page.goto('/#/pages/cart/index');
  await cartRequest;

  await expect(page.locator('[data-testid="cart-item"]').first()).toBeVisible();
  await page.locator('[data-testid="cart-submit"]').click();

  await expect(page).toHaveURL(/#\/pages\/order\/detail\?id=\d+/);
  await expect(page.locator('[data-testid="order-detail-page"]')).toBeVisible();
  await expect(page.locator('[data-testid="order-code"]')).not.toHaveText('');
  await expect(page.locator('[data-testid="order-payable"]')).toContainText('￥');
});
