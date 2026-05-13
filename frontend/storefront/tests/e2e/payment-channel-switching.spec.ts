import { expect, test, type Page } from '@playwright/test';

type PaymentConfig = {
  id: number;
  channel: 'wechat_pay' | 'alipay';
  merchant_name: string;
  merchant_id: string;
  is_sandbox: boolean;
  is_active: boolean;
};

type ActionSheetState = {
  callCount: number;
  itemList: string[];
};

const orderPayload = {
  id: 101,
  order_no: 'ORD-E2E-101',
  customer_id: 1,
  status: 'pending',
  payment_status: 'pending',
  shipping_status: 'unshipped',
  total_amount: '88.00',
  freight_amount: '0.00',
  discount_amount: '0.00',
  payable_amount: '88.00',
  items: [
    {
      id: 1,
      product_id: 1,
      product_name: 'E2E 测试商品',
      quantity: 1,
      subtotal: '88.00',
      unit_price: '88.00',
      sku_code: 'SKU-E2E',
      sku_specs: [],
    },
  ],
};

async function installActionSheetObserver(page: Page, nextTapIndex = 0) {
  await page.evaluate(async (tapIndex) => {
    const patchUni = () => {
      const uniRef = (window as any).uni;
      if (!uniRef || uniRef.__e2eActionSheetInstalled) {
        return Boolean(uniRef?.__e2eActionSheetInstalled);
      }
      (window as any).__e2eActionSheetState = { callCount: 0, itemList: [] };
      uniRef.showActionSheet = (options: Record<string, unknown> = {}) => {
        (window as any).__e2eActionSheetState = {
          callCount: Number((window as any).__e2eActionSheetState?.callCount || 0) + 1,
          itemList: Array.isArray(options.itemList) ? options.itemList.map((item: unknown) => String(item)) : [],
        };
        if (typeof options.success === 'function') {
          options.success({ tapIndex });
        }
        return { errMsg: 'showActionSheet:ok' };
      };
      uniRef.__e2eActionSheetInstalled = true;
      return true;
    };

    if (patchUni()) return;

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
          reject(new Error('Timed out waiting for uni.showActionSheet'));
        }
      }, 50);
    });
  }, nextTapIndex);
}

async function readActionSheetState(page: Page): Promise<ActionSheetState> {
  return page.evaluate(
    () =>
      ((window as any).__e2eActionSheetState || {
        callCount: 0,
        itemList: [],
      }) as ActionSheetState,
  );
}

test.describe('支付渠道切换', () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem('storefront_access_token', 'e2e-token');
      window.localStorage.setItem('storefront_refresh_token', 'e2e-refresh-token');
    });
  });

  test('单渠道激活时不展示选择面板，并能在同会话内感知后台切换', async ({ page }) => {
    let currentConfigs: PaymentConfig[] = [
      { id: 1, channel: 'wechat_pay', merchant_name: '微信商户', merchant_id: 'wx-001', is_sandbox: true, is_active: true },
    ];
    const paidChannels: string[] = [];

    await page.route('**/api/store/orders/101', async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(orderPayload) });
    });
    await page.route('**/api/store/products/1/review-permission', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ can_review: false, pending_items: [] }),
      });
    });
    await page.route('**/api/payment-configs/binding/active', async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(currentConfigs) });
    });
    await page.route('**/api/store/orders/101/pay', async (route) => {
      const payload = route.request().postDataJSON() as { channel: string };
      paidChannels.push(payload.channel);
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ payment_id: paidChannels.length, channel: payload.channel, credential: { out_trade_no: `TX-${paidChannels.length}` } }),
      });
    });
    await page.route('**/api/payment/callback/*', async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ detail: 'ok' }) });
    });

    await page.goto('/#/pages/order/detail?id=101');
    await expect(page.locator('[data-testid="order-detail-page"]')).toBeVisible();
    await installActionSheetObserver(page);

    await page.locator('[data-testid="pay-now"]').click();
    await expect.poll(() => paidChannels.length).toBe(1);
    expect(paidChannels[0]).toBe('wechat_pay');
    expect((await readActionSheetState(page)).callCount).toBe(0);

    currentConfigs = [
      { id: 2, channel: 'alipay', merchant_name: '支付宝商户', merchant_id: 'ali-001', is_sandbox: true, is_active: true },
    ];

    await page.locator('[data-testid="pay-now"]').click();
    await expect.poll(() => paidChannels.length).toBe(2);
    expect(paidChannels[1]).toBe('alipay');
    expect((await readActionSheetState(page)).callCount).toBe(0);
  });

  test('双渠道激活时展示选择面板，并仅展示已激活渠道', async ({ page }) => {
    const currentConfigs: PaymentConfig[] = [
      { id: 1, channel: 'wechat_pay', merchant_name: '微信商户', merchant_id: 'wx-001', is_sandbox: true, is_active: true },
      { id: 2, channel: 'alipay', merchant_name: '支付宝商户', merchant_id: 'ali-001', is_sandbox: true, is_active: true },
    ];
    const paidChannels: string[] = [];

    await page.route('**/api/store/orders/101', async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(orderPayload) });
    });
    await page.route('**/api/store/products/1/review-permission', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ can_review: false, pending_items: [] }),
      });
    });
    await page.route('**/api/payment-configs/binding/active', async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(currentConfigs) });
    });
    await page.route('**/api/store/orders/101/pay', async (route) => {
      const payload = route.request().postDataJSON() as { channel: string };
      paidChannels.push(payload.channel);
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ payment_id: 1, channel: payload.channel, credential: { out_trade_no: 'TX-MULTI-1' } }),
      });
    });
    await page.route('**/api/payment/callback/*', async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ detail: 'ok' }) });
    });

    await page.goto('/#/pages/order/detail?id=101');
    await expect(page.locator('[data-testid="order-detail-page"]')).toBeVisible();
    await installActionSheetObserver(page, 1);

    await page.locator('[data-testid="pay-now"]').click();
    await expect.poll(() => paidChannels.length).toBe(1);
    expect(paidChannels[0]).toBe('alipay');

    const actionSheetState = await readActionSheetState(page);
    expect(actionSheetState.callCount).toBe(1);
    expect(actionSheetState.itemList.some((item) => item.includes('微信支付'))).toBeTruthy();
    expect(actionSheetState.itemList.some((item) => item.includes('支付宝'))).toBeTruthy();
    expect(actionSheetState.itemList).toHaveLength(2);
  });
});
