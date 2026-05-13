import { expect, test, type APIRequestContext, type Page } from '@playwright/test';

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
  skus?: Array<{ id: number; stock: number }>;
};

type StoreProfile = {
  user_id: number;
  customer_id: number;
  username: string;
  email: string;
  phone?: string | null;
  avatar_url?: string | null;
  level?: { id: number; name: string; code: string; icon?: string | null } | null;
  coupon_count: number;
  available_coupon_count: number;
  order_count: number;
};

type UserAddress = {
  id: number;
  contact: string;
  phone: string;
  province: string;
  city: string;
  district: string;
  detail: string;
  is_default: boolean;
};

const apiBaseURL = process.env.PLAYWRIGHT_API_BASE_URL || 'http://localhost:8000/api';
const demoPhone = process.env.PLAYWRIGHT_E2E_PHONE || '18800000001';
const demoPassword = 'Phone@12345';

async function loginOrRegister(request: APIRequestContext, phone: string): Promise<TokenResponse> {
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
  const response = await request.get(`${apiBaseURL}/user/profile`, { headers: authHeaders });
  expect(response.ok()).toBeTruthy();
  const payload = (await response.json()) as { code: number; data: StoreProfile };
  expect(payload.code).toBe(0);
  return payload.data;
}

async function seedSession(page: Page, token: TokenResponse, profile: StoreProfile) {
  await page.goto('/#/');
  await page.evaluate(
    ({ accessToken, refreshToken, currentProfile }) => {
      localStorage.setItem('storefront_access_token', accessToken);
      localStorage.setItem('storefront_refresh_token', refreshToken);
      localStorage.setItem('storefront_profile', JSON.stringify(currentProfile));
    },
    { accessToken: token.access_token, refreshToken: token.refresh_token, currentProfile: profile },
  );
}

async function listAddresses(request: APIRequestContext, authHeaders: Record<string, string>) {
  const response = await request.get(`${apiBaseURL}/user/address`, { headers: authHeaders });
  expect(response.ok()).toBeTruthy();
  const payload = (await response.json()) as { code: number; data: UserAddress[] };
  expect(payload.code).toBe(0);
  return payload.data;
}

async function clearAddresses(request: APIRequestContext, authHeaders: Record<string, string>) {
  const addresses = await listAddresses(request, authHeaders);
  for (const item of addresses) {
    const response = await request.delete(`${apiBaseURL}/user/address/${item.id}`, { headers: authHeaders });
    expect(response.ok()).toBeTruthy();
  }
}

async function pickProduct(request: APIRequestContext): Promise<ProductDetail> {
  const listResponse = await request.get(`${apiBaseURL}/products?page=1&page_size=20&status=active`);
  expect(listResponse.ok()).toBeTruthy();
  const listPayload = (await listResponse.json()) as { items: ProductListItem[] };
  const candidate = listPayload.items.find((item) => item.stock > 0);
  expect(candidate).toBeTruthy();
  const detailResponse = await request.get(`${apiBaseURL}/products/${candidate!.id}`);
  expect(detailResponse.ok()).toBeTruthy();
  return (await detailResponse.json()) as ProductDetail;
}

async function seedCart(request: APIRequestContext, authHeaders: Record<string, string>) {
  const product = await pickProduct(request);
  const sku = product.skus?.find((item) => item.stock > 0) || product.skus?.[0];
  expect(sku).toBeTruthy();
  await request.post(`${apiBaseURL}/cart/clear`, { headers: authHeaders });
  const addResponse = await request.post(`${apiBaseURL}/cart/items`, {
    headers: authHeaders,
    data: { product_id: product.id, sku_id: sku!.id, quantity: 1 },
  });
  expect(addResponse.ok()).toBeTruthy();
}

test.beforeEach(async ({ page, request }) => {
  const token = await loginOrRegister(request, demoPhone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  const profile = await getProfile(request, authHeaders);
  await seedSession(page, token, profile);
});

test('个人中心新增默认地址后同步显示', async ({ page, request }) => {
  const token = await loginOrRegister(request, demoPhone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  await clearAddresses(request, authHeaders);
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

  await page.goto('/#/pages/user/index');
  await expect(page.locator('[data-testid="user-page"]')).toBeVisible();
  await expect(page.locator('[data-testid="user-address-card"] .stat-value')).toContainText('1');
  await expect(page.locator('[data-testid="user-default-address"]')).toContainText('演示会员');
  await expect(page.locator('[data-testid="user-default-address"]')).toContainText('网商路 699 号');
  await page.locator('[data-testid="user-menu-address"]').click();
  await expect(page.locator('[data-testid="address-list-page"]')).toBeVisible();
  await expect(page.locator('[data-testid="address-card"]').first()).toContainText('演示会员');
});

test('空地址页仅显示一个新增地址入口', async ({ page, request }) => {
  const token = await loginOrRegister(request, demoPhone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  await clearAddresses(request, authHeaders);

  await page.goto('/#/pages/user/address/index');
  await expect(page.locator('[data-testid="address-list-page"]')).toBeVisible();
  await expect(page.locator('uni-button').filter({ hasText: '新增地址' })).toHaveCount(1);
  await expect(page.locator('[data-testid="address-add-button"]')).toHaveCount(0);
});

test('无默认地址时提交订单会拦截并跳转地址页', async ({ page, request }) => {
  const token = await loginOrRegister(request, demoPhone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  await clearAddresses(request, authHeaders);
  await seedCart(request, authHeaders);

  await page.goto('/#/pages/cart/index');
  await expect(page.locator('[data-testid="cart-page"]')).toBeVisible();
  await page.locator('[data-testid="cart-submit"]').click();

  await expect(page.getByText('请先添加收货地址')).toBeVisible();
  await expect(page).toHaveURL(/#\/pages\/user\/address\/edit/);
  await expect(page.locator('[data-testid="address-edit-page"]')).toBeVisible();
});

test('新增地址保存后自动回到结算页', async ({ page, request }) => {
  const token = await loginOrRegister(request, demoPhone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  await clearAddresses(request, authHeaders);
  await seedCart(request, authHeaders);

  await page.goto('/#/pages/cart/index');
  await expect(page.locator('[data-testid="cart-page"]')).toBeVisible();
  await page.locator('[data-testid="cart-submit"]').click();

  await expect(page).toHaveURL(/#\/pages\/user\/address\/edit/);
  await page.locator('[data-testid="address-contact-input"]').locator('input').fill('演示收货人');
  await page.locator('[data-testid="address-phone-input"]').locator('input').fill(demoPhone);
  await page.locator('[data-testid="address-province-input"]').locator('input').fill('浙江省');
  await page.locator('[data-testid="address-city-input"]').locator('input').fill('杭州市');
  await page.locator('[data-testid="address-district-input"]').locator('input').fill('滨江区');
  await page.locator('[data-testid="address-detail-input"]').locator('textarea').fill('网商路 699 号');
  await page.locator('[data-testid="address-save-button"]').click();

  await expect(page).toHaveURL(/#\/pages\/order\/checkout\?ids=/);
  await expect(page.locator('[data-testid="order-checkout-page"]')).toBeVisible();
});

test('默认地址不完整时提交订单会拦截并跳转编辑页', async ({ page, request }) => {
  const token = await loginOrRegister(request, demoPhone);
  const authHeaders = { Authorization: `Bearer ${token.access_token}` };
  await clearAddresses(request, authHeaders);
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
  const created = ((await createResponse.json()) as { code: number; data: UserAddress }).data;
  const updateResponse = await request.put(`${apiBaseURL}/user/address/${created.id}`, {
    headers: authHeaders,
    data: {
      district: ' ',
    },
  });
  expect(updateResponse.ok()).toBeTruthy();
  await seedCart(request, authHeaders);

  await page.goto('/#/pages/cart/index');
  await expect(page.locator('[data-testid="cart-page"]')).toBeVisible();
  await page.locator('[data-testid="cart-submit"]').click();

  await expect(page).toHaveURL(new RegExp(`#\\/pages\\/user\\/address\\/edit\\?id=${created.id}`));
  await expect(page.locator('[data-testid="address-edit-page"]')).toBeVisible();
});
