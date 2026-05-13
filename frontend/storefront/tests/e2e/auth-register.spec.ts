import { expect, test } from '@playwright/test';

test('新用户可以通过注册页完成注册并自动登录', async ({ page }) => {
  const stamp = Date.now();
  const username = `e2e_user_${stamp}`;
  const email = `e2e_user_${stamp}@example.com`;
  const password = 'StrongPass@123';

  await page.goto('/#/pages/register/index');

  await expect(page.locator('[data-testid="register-page"]')).toBeVisible();

  await page.locator('[data-testid="register-username-input"] input').fill(username);
  await page.locator('[data-testid="register-email-input"] input').fill(email);
  await page.locator('[data-testid="register-password-input"] input').fill(password);
  await page.locator('[data-testid="register-confirm-password-input"] input').fill('Mismatch@123');
  await page.locator('[data-testid="register-submit"]').click();

  await expect(page.locator('[data-testid="register-submit-error"]')).toContainText('请先修正表单中的错误');
  await expect(page.locator('text=两次输入的密码不一致')).toBeVisible();

  await page.locator('[data-testid="register-confirm-password-input"] input').fill(password);
  await page.locator('[data-testid="register-submit"]').click();

  await page.waitForURL(/#\/pages\/user\/index/);
  await expect(page.locator('[data-testid="user-page"]')).toBeVisible();
  await expect(page.locator(`text=${username}`)).toBeVisible();
});
