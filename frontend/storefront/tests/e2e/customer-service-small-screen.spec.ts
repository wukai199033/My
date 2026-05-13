import { expect, test, type Page } from '@playwright/test';

const mockedConversationId = 88;
const mockedVisitorId = 'e2e-small-screen-visitor';

const mockedConversation = {
  id: mockedConversationId,
  customer_id: null,
  visitor_identifier: mockedVisitorId,
  customer_name: '小屏访客',
  customer_avatar_url: null,
  status: 'active',
  created_at: '2026-05-12T09:00:00Z',
  updated_at: '2026-05-12T09:05:00Z',
  unread_count: 2,
};

const mockedMessages = [
  {
    id: 1001,
    conversation_id: mockedConversationId,
    sender_type: 'staff',
    sender_id: 9,
    sender_name: '客服小助手',
    sender_avatar_url: null,
    content: '您好，这里是在线客服，请问需要什么帮助？',
    message_type: 'text',
    created_at: '2026-05-12T09:00:00Z',
    is_read: false,
  },
  {
    id: 1002,
    conversation_id: mockedConversationId,
    sender_type: 'customer',
    sender_id: null,
    sender_name: '小屏访客',
    sender_avatar_url: null,
    content: '我想确认小屏模式下输入框会不会被挡住。',
    message_type: 'text',
    created_at: '2026-05-12T09:01:00Z',
    is_read: true,
  },
  {
    id: 1003,
    conversation_id: mockedConversationId,
    sender_type: 'staff',
    sender_id: 9,
    sender_name: '客服小助手',
    sender_avatar_url: null,
    content: '这次已经把消息区和输入区改成小屏专用布局。',
    message_type: 'text',
    created_at: '2026-05-12T09:02:00Z',
    is_read: false,
  },
  {
    id: 1004,
    conversation_id: mockedConversationId,
    sender_type: 'customer',
    sender_id: null,
    sender_name: '小屏访客',
    sender_avatar_url: null,
    content: '我现在继续测试键盘弹起时的可视区域。',
    message_type: 'text',
    created_at: '2026-05-12T09:03:00Z',
    is_read: true,
  },
];

test.use({
  viewport: { width: 375, height: 812 },
  isMobile: true,
  hasTouch: true,
});

async function installMockRealtime(page: Page) {
  await page.addInitScript((visitorIdentifier: string) => {
    let visualViewportHeight = window.innerHeight;
    let visualViewportOffsetTop = 0;
    const viewportListeners = new Map<string, Set<EventListener>>();

    const registerListener = (type: string, callback: EventListener) => {
      if (!viewportListeners.has(type)) {
        viewportListeners.set(type, new Set<EventListener>());
      }
      viewportListeners.get(type)!.add(callback);
    };

    const unregisterListener = (type: string, callback: EventListener) => {
      viewportListeners.get(type)?.delete(callback);
    };

    const emitViewportEvent = (type: string) => {
      viewportListeners.get(type)?.forEach((listener) => listener(new Event(type)));
    };

    const visualViewportMock = {
      get width() {
        return window.innerWidth;
      },
      get height() {
        return visualViewportHeight;
      },
      get offsetTop() {
        return visualViewportOffsetTop;
      },
      get offsetLeft() {
        return 0;
      },
      get pageTop() {
        return 0;
      },
      get pageLeft() {
        return 0;
      },
      get scale() {
        return 1;
      },
      addEventListener(type: string, callback: EventListener) {
        registerListener(type, callback);
      },
      removeEventListener(type: string, callback: EventListener) {
        unregisterListener(type, callback);
      },
      dispatchEvent(event: Event) {
        emitViewportEvent(event.type);
        return true;
      },
    };

    Object.defineProperty(window, 'visualViewport', {
      configurable: true,
      value: visualViewportMock,
    });

    Object.defineProperty(window, '__setVisualViewportForE2E', {
      configurable: true,
      value: (nextHeight: number, nextOffsetTop = 0) => {
        visualViewportHeight = nextHeight;
        visualViewportOffsetTop = nextOffsetTop;
        emitViewportEvent('resize');
        emitViewportEvent('scroll');
      },
    });

    Object.defineProperty(window, '__resetVisualViewportForE2E', {
      configurable: true,
      value: () => {
        visualViewportHeight = window.innerHeight;
        visualViewportOffsetTop = 0;
        emitViewportEvent('resize');
        emitViewportEvent('scroll');
      },
    });

    Object.defineProperty(window, 'WebSocket', {
      configurable: true,
      writable: true,
      value: class MockWebSocket {
        static CONNECTING = 0;
        static OPEN = 1;
        static CLOSING = 2;
        static CLOSED = 3;

        url: string;
        readyState = 1;
        private listeners: Record<string, Set<(event?: unknown) => void>> = {
          open: new Set(),
          message: new Set(),
          close: new Set(),
          error: new Set(),
        };

        constructor(url: string) {
          this.url = url;
          window.setTimeout(() => {
            this.listeners.open.forEach((listener) => listener(new Event('open')));
          }, 0);
        }

        addEventListener(type: 'open' | 'message' | 'close' | 'error', callback: (event?: unknown) => void) {
          this.listeners[type]?.add(callback);
        }

        removeEventListener(type: 'open' | 'message' | 'close' | 'error', callback: (event?: unknown) => void) {
          this.listeners[type]?.delete(callback);
        }

        send(payload: string) {
          try {
            const parsed = JSON.parse(payload) as { type?: string };
            if (parsed.type === 'ping') {
              this.listeners.message.forEach((listener) => listener({ data: JSON.stringify({ type: 'pong' }) }));
            }
            if (parsed.type === 'sync') {
              this.listeners.message.forEach((listener) =>
                listener({
                  data: JSON.stringify({
                    type: 'sync',
                    messages: [],
                  }),
                }),
              );
            }
          } catch {
            // Ignore malformed payloads in test double.
          }
        }

        close() {
          this.readyState = 3;
          this.listeners.close.forEach((listener) => listener(new Event('close')));
        }
      },
    });

    window.localStorage.setItem('storefront_visitor_id', visitorIdentifier);
  }, mockedVisitorId);
}

async function mockCustomerServiceEndpoints(page: Page) {
  await page.route('**/api/cs/availability', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        online: true,
        active_staff_count: 2,
        working_hours: '09:00-21:00',
        message: '当前有客服在线',
      }),
    });
  });

  await page.route('**/api/cs/conversations', async (route) => {
    if (route.request().method() !== 'POST') {
      await route.fallback();
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(mockedConversation),
    });
  });

  await page.route(/\/api\/cs\/conversations\/88\/messages\?.*/, async (route) => {
    const method = route.request().method();
    if (method === 'GET') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockedMessages),
      });
      return;
    }

    if (method === 'POST') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockedMessages[mockedMessages.length - 1]),
      });
      return;
    }

    await route.fallback();
  });
}

test('客服小屏面板在 375px 视口下保持完整可见并响应键盘高度变化', async ({ page }) => {
  await installMockRealtime(page);
  await mockCustomerServiceEndpoints(page);

  await page.goto('/#/pages/user/index');
  await expect(page.locator('[data-testid="global-customer-service-entry"]')).toBeVisible();

  await page.locator('[data-testid="global-customer-service-entry"]').click();
  await expect(page.locator('.chat-panel')).toBeVisible();
  await expect(page.locator('.chat-panel')).toHaveClass(/is-compact/);
  await expect(page.locator('.chat-sidebar')).toBeHidden();
  await expect(page.locator('.chat-bubble')).toHaveCount(4);
  await page.waitForTimeout(260);

  const openMetrics = await page.evaluate(() => {
    const panel = document.querySelector('.chat-panel');
    const inputShell = document.querySelector('.chat-input-shell');
    const inputRow = document.querySelector('.chat-input-row');
    const button = document.querySelector('.global-customer-service__button');
    const messageContainer = document.querySelector('.chat-messages');
    const bubbles = [...document.querySelectorAll('.chat-bubble')];
    const lastBubble = bubbles[bubbles.length - 1];
    const content = lastBubble?.querySelector('.chat-bubble__content') || lastBubble;
    const panelRect = panel?.getBoundingClientRect();
    const inputRect = inputRow?.getBoundingClientRect();
    const messageRect = messageContainer?.getBoundingClientRect();
    const bubbleRect = lastBubble?.getBoundingClientRect();
    return {
      panelHeight: panelRect?.height ?? 0,
      panelBottom: panelRect?.bottom ?? 0,
      inputBottom: inputRect?.bottom ?? 0,
      inputPosition: inputShell ? getComputedStyle(inputShell).position : '',
      buttonOpacity: button ? getComputedStyle(button).opacity : '',
      buttonPointerEvents: button ? getComputedStyle(button).pointerEvents : '',
      bubbleFontSize: content ? getComputedStyle(content).fontSize : '',
      bubbleLineHeight: content ? getComputedStyle(content).lineHeight : '',
      lastBubbleVisible: Boolean(messageRect && bubbleRect && bubbleRect.bottom <= messageRect.bottom + 1),
      keyboardToggleVisible: Boolean(document.querySelector('.chat-keyboard-toggle')),
    };
  });

  expect(openMetrics.inputPosition).toBe('sticky');
  expect(Number.parseFloat(openMetrics.buttonOpacity || '1')).toBeLessThan(0.1);
  expect(openMetrics.buttonPointerEvents).toBe('none');
  expect(openMetrics.bubbleFontSize).toBe('12px');
  expect(openMetrics.bubbleLineHeight).toBe('16.8px');
  expect(openMetrics.lastBubbleVisible).toBeTruthy();
  expect(openMetrics.panelBottom).toBeLessThanOrEqual(812);
  expect(openMetrics.inputBottom).toBeLessThanOrEqual(openMetrics.panelBottom);
  expect(openMetrics.keyboardToggleVisible).toBeFalsy();

  await page.evaluate(() => {
    (window as Window & { __setVisualViewportForE2E?: (height: number, offsetTop?: number) => void })
      .__setVisualViewportForE2E?.(520, 0);
  });

  await expect(page.locator('.chat-keyboard-toggle')).toBeVisible();

  const keyboardMetrics = await page.evaluate(() => {
    const panel = document.querySelector('.chat-panel');
    const inputRow = document.querySelector('.chat-input-row');
    const panelRect = panel?.getBoundingClientRect();
    const inputRect = inputRow?.getBoundingClientRect();
    return {
      panelHeight: panelRect?.height ?? 0,
      inputBottom: inputRect?.bottom ?? 0,
      viewportHeight: window.innerHeight,
    };
  });

  expect(keyboardMetrics.panelHeight).toBeLessThan(openMetrics.panelHeight);
  expect(keyboardMetrics.inputBottom).toBeLessThanOrEqual(keyboardMetrics.viewportHeight);
});
