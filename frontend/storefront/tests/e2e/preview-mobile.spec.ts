import { devices, expect, test, type APIRequestContext } from '@playwright/test';

type TokenResponse = {
  access_token: string;
};

type PageEntity = {
  id: number;
  slug: string;
  published_slug?: string | null;
};

type PreviewSession = {
  preview_token: string;
};

const apiBaseURL = process.env.PLAYWRIGHT_API_BASE_URL || 'http://localhost:8000/api';
const adminUsername = process.env.PLAYWRIGHT_ADMIN_USERNAME || 'admin@example.com';
const adminPassword = process.env.PLAYWRIGHT_ADMIN_PASSWORD || 'Admin@123456';

test.use({ ...devices['iPhone 13'] });

async function adminHeaders(request: APIRequestContext) {
  const response = await request.post(`${apiBaseURL}/auth/login`, {
    data: { username: adminUsername, password: adminPassword },
  });
  expect(response.ok()).toBeTruthy();
  const payload = (await response.json()) as TokenResponse;
  return { Authorization: `Bearer ${payload.access_token}` };
}

function buildTextPageSchema(text: string, nodeId: string) {
  return {
    id: `preview_root_${nodeId}`,
    type: 'Page',
    props: {},
    style: {},
    layout: { x: 0, y: 0, w: 24, h: 12 },
    children: [
      {
        id: nodeId,
        type: 'Text',
        props: { text },
        style: {},
        layout: { x: 0, y: 0, w: 24, h: 2 },
        children: [],
      },
    ],
  };
}

async function createDraftPage(request: APIRequestContext, headers: Record<string, string>, slug: string, text: string) {
  const response = await request.post(`${apiBaseURL}/pages`, {
    headers,
    data: {
      name: `预览草稿页 ${slug}`,
      slug,
      terminal_type: 'mobile',
      page_schema: buildTextPageSchema(text, `${slug}_text_v1`),
      navigation: null,
    },
  });
  expect(response.ok()).toBeTruthy();
  return (await response.json()) as PageEntity;
}

async function updateDraftPage(request: APIRequestContext, headers: Record<string, string>, pageId: number, slug: string, text: string) {
  const response = await request.patch(`${apiBaseURL}/pages/${pageId}`, {
    headers,
    data: {
      name: `预览草稿页 ${slug}`,
      slug,
      terminal_type: 'mobile',
      page_schema: buildTextPageSchema(text, `${slug}_text_v2`),
      navigation: null,
    },
  });
  expect(response.ok()).toBeTruthy();
}

async function createPreviewSession(request: APIRequestContext, headers: Record<string, string>, pageId: number) {
  const response = await request.post(`${apiBaseURL}/pages/${pageId}/preview-session`, { headers });
  expect(response.ok()).toBeTruthy();
  return (await response.json()) as PreviewSession;
}

async function publishPage(request: APIRequestContext, headers: Record<string, string>, pageId: number) {
  const response = await request.post(`${apiBaseURL}/pages/${pageId}/publish`, { headers });
  expect(response.ok()).toBeTruthy();
}

test('同一手机草稿预览链接可在保存后读取最新草稿', async ({ page, request }) => {
  const headers = await adminHeaders(request);
  const slug = `e2e-preview-mobile-${Date.now()}`;
  const created = await createDraftPage(request, headers, slug, '草稿预览版本 V1');
  const previewSession = await createPreviewSession(request, headers, created.id);

  const firstPreviewResponse = page.waitForResponse((response) => response.url().includes(`/api/pages/preview/${previewSession.preview_token}`) && response.ok());
  await page.goto(`/#/pages/preview/index?previewToken=${previewSession.preview_token}`);
  await firstPreviewResponse;

  await expect(page.locator('[data-testid="schema-page"][data-runtime-mode="preview"]')).toBeVisible();
  await expect(page.locator('[data-testid="schema-runtime-badge"]')).toContainText('草稿预览');
  await expect(page.locator('[data-testid="schema-runtime-tip"]')).toContainText('草稿预览仅对持有链接的人可见');
  await expect(page.locator('[data-testid="text-section"]')).toContainText('草稿预览版本 V1');

  await updateDraftPage(request, headers, created.id, slug, '草稿预览版本 V2');

  const secondPreviewResponse = page.waitForResponse((response) => response.url().includes(`/api/pages/preview/${previewSession.preview_token}`) && response.ok());
  await page.reload();
  await secondPreviewResponse;

  await expect(page.locator('[data-testid="text-section"]')).toContainText('草稿预览版本 V2');
});

test('发布态页面不展示草稿提示并标记为已发布', async ({ page, request }) => {
  const headers = await adminHeaders(request);
  const slug = `e2e-published-mobile-${Date.now()}`;
  const created = await createDraftPage(request, headers, slug, '已发布页面内容');
  await publishPage(request, headers, created.id);

  const publishedResponse = page.waitForResponse((response) => response.url().includes(`/api/pages/published/by-slug/${slug}`) && response.ok());
  await page.goto(`/#/pages/activity/index?slug=${slug}`);
  await publishedResponse;

  await expect(page.locator('[data-testid="schema-page"][data-runtime-mode="published"]')).toBeVisible();
  await expect(page.locator('[data-testid="schema-runtime-badge"]')).toContainText('已发布');
  await expect(page.locator('[data-testid="schema-runtime-tip"]')).toHaveCount(0);
  await expect(page.locator('[data-testid="text-section"]')).toContainText('已发布页面内容');
});
