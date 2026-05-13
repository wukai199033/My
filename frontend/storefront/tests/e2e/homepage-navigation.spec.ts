import { expect, test } from '@playwright/test';

test('首页底部导航与人气分类点击正常', async ({ page }) => {
  const forbiddenUploadRequests: string[] = [];

  page.on('request', (request) => {
    if (request.url().includes('localhost:9010/uploads/')) {
      forbiddenUploadRequests.push(request.url());
    }
  });

  await page.goto('/#/');
  await expect(page.locator('[data-testid="schema-page"][data-page-slug="home"]')).toBeVisible();
  await expect(page.locator('[data-testid="schema-loading"]')).toHaveCount(0);

  const homeNav = page.locator('[data-testid="bottom-nav"]').first();
  const popularCategories = page.locator('[data-testid="category-page-section"][data-node-id="home_categories"]');

  await expect(page.locator('[data-testid="bottom-tab"][data-tab-index="1"]').first()).toBeVisible();
  await expect(homeNav).toBeVisible();
  await expect(popularCategories).toBeVisible();

  await homeNav.locator('[data-testid="bottom-tab"][data-tab-index="1"]').click();
  await expect(page.locator('[data-testid="schema-page"][data-page-slug="category"]')).toBeVisible();
  await expect.poll(() => page.url()).toContain('/#/pages/category/index');
  const categoryNav = page.locator('[data-testid="bottom-nav"]').first();
  await expect(page.locator('[data-testid="schema-page"][data-page-slug="category"]')).toBeVisible();
  await expect(categoryNav).toBeVisible();

  await categoryNav.locator('[data-testid="bottom-tab"][data-tab-index="0"]').click();
  await expect.poll(() => page.url()).toContain('/#/');

  await expect(page.locator('[data-testid="schema-page"][data-page-slug="home"]')).toBeVisible();
  await expect(popularCategories).toBeVisible();
  await expect(popularCategories.locator('[data-testid="category-chip"]').first()).toBeVisible();

  const firstCategoryChip = popularCategories.locator('[data-testid="category-chip"]').first();
  const firstCategoryId = await firstCategoryChip.getAttribute('data-category-id');
  expect(firstCategoryId).toBeTruthy();

  await Promise.all([
    page.waitForURL((url) => {
      const href = url.toString();
      if (typeof firstCategoryId === 'string' && Number(firstCategoryId) > 0) {
        return href.includes(`/pages/goods/list?category_id=${firstCategoryId}`);
      }
      return href.includes('/pages/activity/index') || href.includes('/pages/goods/list?');
    }),
    firstCategoryChip.click(),
  ]);

  await expect(
    page.locator('[data-testid="goods-list-page"]').or(page.locator('[data-testid="schema-page"][data-page-slug="activity"]')),
  ).toBeVisible();
  await expect(forbiddenUploadRequests).toEqual([]);
});
