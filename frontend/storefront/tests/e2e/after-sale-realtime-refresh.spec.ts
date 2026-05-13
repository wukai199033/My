import { expect, test, type APIRequestContext, type Page, type WebSocket } from '@playwright/test';

type TokenResponse = {
  access_token: string;
};

type ProductResponse = {
  id: number;
  skus: Array<{ id: number }>;
};

type OrderResponse = {
  id: number;
  items: Array<{ id: number }>;
  status: string;
  payment_status: string;
  shipping_status?: string;
};

type LogisticsOption = {
  id: number;
  name: string;
  code: string;
};

type ShipAddressOption = {
  id: number;
};

type AfterSaleDetailResponse = {
  id: number;
  status: string;
  return_address_token: string;
};

const apiBaseURL = process.env.PLAYWRIGHT_API_BASE_URL || 'http://localhost:8001/api';
const adminEmail = process.env.PLAYWRIGHT_ADMIN_EMAIL || 'admin@example.com';
const adminPassword = process.env.PLAYWRIGHT_ADMIN_PASSWORD || 'Admin@123456';

async function login(request: APIRequestContext, username: string, password: string): Promise<string> {
  const response = await request.post(`${apiBaseURL}/auth/login`, {
    data: { username, password },
  });
  expect(response.ok()).toBeTruthy();
  return ((await response.json()) as TokenResponse).access_token;
}

async function createAdminProduct(request: APIRequestContext, adminToken: string, suffix: string): Promise<ProductResponse> {
  const authHeaders = { Authorization: `Bearer ${adminToken}` };
  const categoryResponse = await request.post(`${apiBaseURL}/product-categories`, {
    headers: authHeaders,
    data: {
      name: `售后实时验证分类-${suffix}`,
      code: `after-sale-realtime-cat-${suffix}`,
    },
  });
  expect(categoryResponse.ok()).toBeTruthy();
  const category = (await categoryResponse.json()) as { id: number };

  const productResponse = await request.post(`${apiBaseURL}/products`, {
    headers: authHeaders,
    data: {
      category_id: category.id,
      name: `售后实时验证商品-${suffix}`,
      slug: `after-sale-realtime-product-${suffix}`,
      price: '129.00',
      stock: 100,
      cover_image: '/uploads/products/after-sale-benchmark.png',
      images: ['/uploads/products/after-sale-benchmark.png'],
      status: 'active',
    },
  });
  expect(productResponse.ok()).toBeTruthy();
  return (await productResponse.json()) as ProductResponse;
}

async function ensureActiveWechatPaymentConfig(request: APIRequestContext, adminToken: string, suffix: string) {
  const adminHeaders = { Authorization: `Bearer ${adminToken}` };
  const listResponse = await request.get(`${apiBaseURL}/payment-configs?channel=wechat_pay&page=1&page_size=20`, {
    headers: adminHeaders,
  });
  expect(listResponse.ok()).toBeTruthy();
  const payload = (await listResponse.json()) as { items: Array<{ id: number; is_active: boolean }> };
  const active = payload.items.find((item) => item.is_active);
  if (active) {
    return active.id;
  }

  const existing = payload.items[0];
  if (existing) {
    const activateResponse = await request.post(`${apiBaseURL}/payment-configs/${existing.id}/activate`, {
      headers: adminHeaders,
      data: { is_active: true },
    });
    expect(activateResponse.ok()).toBeTruthy();
    return existing.id;
  }

  const createResponse = await request.post(`${apiBaseURL}/payment-configs`, {
    headers: adminHeaders,
    data: {
      channel: 'wechat_pay',
      merchant_name: 'E2E 微信商户',
      merchant_id: `wx-e2e-${suffix}`,
      app_id: `wx-e2e-app-${suffix}`,
      is_sandbox: true,
      is_active: true,
      callback_url: 'http://localhost:8001/api/payment/callback/wechat_pay',
    },
  });
  expect(createResponse.ok()).toBeTruthy();
  const created = (await createResponse.json()) as { id: number };
  return created.id;
}

async function registerBuyer(request: APIRequestContext, suffix: string) {
  const username = `after-sale-e2e-${suffix}`;
  const email = `${username}@example.com`;
  const numericSuffix = Array.from(suffix).reduce((acc, char) => acc + char.charCodeAt(0), 0) % 1_000_000;
  const phone = `13${String(numericSuffix).padStart(6, '0')}001`;
  const password = 'Admin12345';
  const registerResponse = await request.post(`${apiBaseURL}/auth/register`, {
    data: { username, email, phone, password },
  });
  expect(registerResponse.ok()).toBeTruthy();

  const buyerToken = await login(request, username, password);
  return { username, password, phone, buyerToken };
}

async function createBuyerAddress(request: APIRequestContext, buyerToken: string, phone: string) {
  const response = await request.post(`${apiBaseURL}/user/address`, {
    headers: { Authorization: `Bearer ${buyerToken}` },
    data: {
      contact: '实时验证用户',
      phone,
      province_code: '310000',
      city_code: '310100',
      district_code: '310112',
      province: '上海市',
      city: '市辖区',
      district: '闵行区',
      detail: '申虹路 88 号 1 幢',
      is_default: true,
    },
  });
  expect.soft(response.ok(), await response.text()).toBeTruthy();
  expect(response.ok()).toBeTruthy();
  const payload = (await response.json()) as { code: number; data: { id: number } };
  return payload.data.id;
}

async function createPaidShippedOrder(
  request: APIRequestContext,
  options: {
    buyerToken: string;
    adminToken: string;
    product: ProductResponse;
    addressId: number;
    suffix: string;
  },
): Promise<OrderResponse> {
  const { buyerToken, adminToken, product, addressId, suffix } = options;
  const buyerHeaders = { Authorization: `Bearer ${buyerToken}` };
  const adminHeaders = { Authorization: `Bearer ${adminToken}` };
  const createOrderResponse = await request.post(`${apiBaseURL}/store/orders`, {
    headers: buyerHeaders,
    data: {
      address_id: addressId,
      items: [{ product_id: product.id, sku_id: product.skus[0].id, quantity: 1 }],
    },
  });
  expect(createOrderResponse.ok()).toBeTruthy();
  const order = (await createOrderResponse.json()) as OrderResponse;

  const payResponse = await request.post(`${apiBaseURL}/store/orders/${order.id}/pay`, {
    headers: buyerHeaders,
    data: { channel: 'wechat_pay' },
  });
  expect.soft(payResponse.ok(), await payResponse.text()).toBeTruthy();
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
      const latestResponse = await request.get(`${apiBaseURL}/store/orders/${order.id}`, { headers: buyerHeaders });
      if (!latestResponse.ok()) {
        return 'missing';
      }
      const latest = (await latestResponse.json()) as OrderResponse;
      return `${latest.status}:${latest.payment_status}`;
    })
    .toBe('paid:success');

  const companyResponse = await request.get(`${apiBaseURL}/logistics/companies/options`, {
    headers: adminHeaders,
  });
  expect(companyResponse.ok()).toBeTruthy();
  let company = ((await companyResponse.json()) as LogisticsOption[])[0];
  if (!company) {
    const createCompanyResponse = await request.post(`${apiBaseURL}/logistics/companies`, {
      headers: adminHeaders,
      data: {
        name: '顺丰速运',
        code: `SF-${suffix}`,
        phone: '95338',
        enabled: true,
      },
    });
    expect(createCompanyResponse.ok()).toBeTruthy();
    const created = (await createCompanyResponse.json()) as LogisticsOption;
    company = { id: created.id, name: created.name, code: created.code };
  }

  const shipAddressResponse = await request.get(`${apiBaseURL}/ship-addresses/options`, {
    headers: adminHeaders,
  });
  expect(shipAddressResponse.ok()).toBeTruthy();
  let shipAddress = ((await shipAddressResponse.json()) as ShipAddressOption[])[0];
  if (!shipAddress) {
    const createShipAddressResponse = await request.post(`${apiBaseURL}/ship-addresses`, {
      headers: adminHeaders,
      data: {
        contact: '售后验证仓',
        phone: '021-60000001',
        province_code: '310000',
        city_code: '310100',
        district_code: '310112',
        province: '上海市',
        city: '市辖区',
        district: '闵行区',
        detail: '申虹路 88 号 1 幢',
        is_default: true,
      },
    });
    expect.soft(createShipAddressResponse.ok(), await createShipAddressResponse.text()).toBeTruthy();
    expect(createShipAddressResponse.ok()).toBeTruthy();
    shipAddress = (await createShipAddressResponse.json()) as ShipAddressOption;
  }

  const shipResponse = await request.post(`${apiBaseURL}/orders/${order.id}/ship`, {
    headers: {
      ...adminHeaders,
      'X-Idempotency-Key': `after-sale-e2e-ship-${suffix}`,
    },
    data: {
      logistics_company_id: company.id,
      ship_address_id: shipAddress.id,
      tracking_number: `SHIP-${suffix}`,
    },
  });
  expect(shipResponse.ok()).toBeTruthy();

  await expect
    .poll(async () => {
      const latestResponse = await request.get(`${apiBaseURL}/store/orders/${order.id}`, { headers: buyerHeaders });
      if (!latestResponse.ok()) {
        return 'missing';
      }
      const latest = (await latestResponse.json()) as OrderResponse;
      return `${latest.status}:${latest.payment_status}:${latest.shipping_status}`;
    })
    .toBe('shipped:success:shipped');

  const finalOrderResponse = await request.get(`${apiBaseURL}/store/orders/${order.id}`, { headers: buyerHeaders });
  expect(finalOrderResponse.ok()).toBeTruthy();
  return (await finalOrderResponse.json()) as OrderResponse;
}

async function createWaitReturnAfterSaleCase(request: APIRequestContext) {
  const suffix = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
  const adminToken = await login(request, adminEmail, adminPassword);
  await ensureActiveWechatPaymentConfig(request, adminToken, suffix);
  const product = await createAdminProduct(request, adminToken, suffix);
  const buyer = await registerBuyer(request, suffix);
  const addressId = await createBuyerAddress(request, buyer.buyerToken, buyer.phone);
  const order = await createPaidShippedOrder(request, {
    buyerToken: buyer.buyerToken,
    adminToken,
    product,
    addressId,
    suffix,
  });

  const afterSaleResponse = await request.post(`${apiBaseURL}/after-sales`, {
    headers: {
      Authorization: `Bearer ${buyer.buyerToken}`,
      'X-Idempotency-Key': `after-sale-e2e-create-${suffix}`,
    },
    data: {
      order_id: order.id,
      order_item_id: order.items[0].id,
      type: 'return_refund',
      reason: '物流异常',
      description: `售后实时刷新验证 ${suffix}`,
      images: ['/uploads/after-sales/benchmark-evidence.png'],
    },
  });
  expect(afterSaleResponse.ok()).toBeTruthy();
  const afterSale = (await afterSaleResponse.json()) as AfterSaleDetailResponse;
  expect(afterSale.status).toBe('wait_return');

  return {
    adminToken,
    buyerToken: buyer.buyerToken,
    afterSaleId: afterSale.id,
    returnAddressToken: afterSale.return_address_token,
    suffix,
  };
}

async function installBuyerToken(page: Page, buyerToken: string) {
  await page.addInitScript((token: string) => {
    window.localStorage.setItem('storefront_access_token', token);
  }, buyerToken);
}

async function waitForRealtimeSocket(page: Page): Promise<WebSocket> {
  return page.waitForEvent('websocket', {
    predicate: (socket) => socket.url().includes('/ws/store/orders'),
    timeout: 20_000,
  });
}

test.describe('售后页实时刷新', () => {
  test.setTimeout(120_000);

  test('售后详情页在完成态事件后自动刷新', async ({ page, request }) => {
    const seeded = await createWaitReturnAfterSaleCase(request);
    await installBuyerToken(page, seeded.buyerToken);

    let detailRequestCount = 0;
    page.on('response', (response) => {
      if (response.url().includes(`/api/after-sales/${seeded.afterSaleId}`) && response.request().method() === 'GET') {
        detailRequestCount += 1;
      }
    });

    const socketPromise = waitForRealtimeSocket(page);
    await page.goto(`/#/pages/after-sale/detail?id=${seeded.afterSaleId}`);
    await socketPromise;

    await expect(page.locator('[data-testid="after-sale-detail-page"]')).toBeVisible();
    await expect(page.locator('[data-testid="after-sale-detail-status"]')).toHaveText('待退货');
    const initialRequestCount = detailRequestCount;

    const submitResponse = await request.put(`${apiBaseURL}/after-sales/${seeded.afterSaleId}/return-ship`, {
      headers: {
        Authorization: `Bearer ${seeded.buyerToken}`,
        'X-Idempotency-Key': `after-sale-e2e-return-ship-${seeded.suffix}`,
      },
      data: {
        return_logistics_company: 'SF',
        return_tracking_no: `RETURN-${seeded.suffix}`,
        return_address_token: seeded.returnAddressToken,
      },
    });
    expect(submitResponse.ok()).toBeTruthy();

    await expect
      .poll(async () => {
        const afterSaleResponse = await request.get(`${apiBaseURL}/after-sales/${seeded.afterSaleId}`, {
          headers: { Authorization: `Bearer ${seeded.buyerToken}` },
        });
        if (!afterSaleResponse.ok()) {
          return 'missing';
        }
        const payload = (await afterSaleResponse.json()) as AfterSaleDetailResponse;
        return payload.status;
      })
      .toBe('returned');

    const qualityResponse = await request.post(`${apiBaseURL}/admin/after-sales/${seeded.afterSaleId}/quality-inspection`, {
      headers: {
        Authorization: `Bearer ${seeded.adminToken}`,
        'X-Idempotency-Key': `after-sale-e2e-quality-${seeded.suffix}`,
      },
      data: {
        passed: true,
        tracking_no: `RETURN-${seeded.suffix}`,
        note: 'E2E quality pass',
      },
    });
    expect(qualityResponse.ok()).toBeTruthy();

    await expect(page.locator('[data-testid="after-sale-detail-status"]')).toHaveText('已完成', { timeout: 30_000 });
    await expect.poll(() => detailRequestCount).toBeGreaterThan(initialRequestCount);
  });

  test('售后列表页在完成态事件后自动刷新', async ({ page, request }) => {
    const seeded = await createWaitReturnAfterSaleCase(request);
    await installBuyerToken(page, seeded.buyerToken);

    let listRequestCount = 0;
    page.on('response', (response) => {
      if (response.url().includes('/api/after-sales?page=1&page_size=20') && response.request().method() === 'GET') {
        listRequestCount += 1;
      }
    });

    const socketPromise = waitForRealtimeSocket(page);
    await page.goto('/#/pages/after-sale/list');
    await socketPromise;

    const item = page.locator(`[data-testid="after-sale-list-item"][data-after-sale-id="${seeded.afterSaleId}"]`);
    await expect(page.locator('[data-testid="after-sale-list-page"]')).toBeVisible();
    await expect(item).toBeVisible();
    await expect(item.locator('[data-testid="after-sale-list-status"]')).toHaveText('待退货');
    const initialRequestCount = listRequestCount;

    const submitResponse = await request.put(`${apiBaseURL}/after-sales/${seeded.afterSaleId}/return-ship`, {
      headers: {
        Authorization: `Bearer ${seeded.buyerToken}`,
        'X-Idempotency-Key': `after-sale-e2e-list-return-ship-${seeded.suffix}`,
      },
      data: {
        return_logistics_company: 'SF',
        return_tracking_no: `RETURN-LIST-${seeded.suffix}`,
        return_address_token: seeded.returnAddressToken,
      },
    });
    expect(submitResponse.ok()).toBeTruthy();

    await expect
      .poll(async () => {
        const afterSaleResponse = await request.get(`${apiBaseURL}/after-sales/${seeded.afterSaleId}`, {
          headers: { Authorization: `Bearer ${seeded.buyerToken}` },
        });
        if (!afterSaleResponse.ok()) {
          return 'missing';
        }
        const payload = (await afterSaleResponse.json()) as AfterSaleDetailResponse;
        return payload.status;
      })
      .toBe('returned');

    const qualityResponse = await request.post(`${apiBaseURL}/admin/after-sales/${seeded.afterSaleId}/quality-inspection`, {
      headers: {
        Authorization: `Bearer ${seeded.adminToken}`,
        'X-Idempotency-Key': `after-sale-e2e-list-quality-${seeded.suffix}`,
      },
      data: {
        passed: true,
        tracking_no: `RETURN-LIST-${seeded.suffix}`,
        note: 'E2E quality pass',
      },
    });
    expect(qualityResponse.ok()).toBeTruthy();

    await expect(item.locator('[data-testid="after-sale-list-status"]')).toHaveText('已完成', { timeout: 30_000 });
    await expect.poll(() => listRequestCount).toBeGreaterThan(initialRequestCount);
  });
});
