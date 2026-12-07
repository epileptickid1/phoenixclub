import { randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { test, expect } from './playwright.mjs';
import { installStaffSession, adminHeaders } from './admin.mjs';

test('customer administration revokes access; staff logout propagates between tabs', async ({ page, browser, request }) => {
  const headers = await adminHeaders(request);
  const email = `access-${randomUUID()}@example.com`;
  await page.goto('/auth');
  await page.getByRole('button', { name: 'Реєстрація', exact: true }).click();
  await page.getByLabel('Електронна пошта', { exact: true }).fill(email);
  await page.getByLabel('Пароль', { exact: true }).fill('Browser-test-password-123');
  await page.getByRole('button', { name: 'Створити обліковий запис', exact: true }).click();
  await expect(page).toHaveURL(/\/account$/);
  await page.getByRole('button', { name: 'Чат із магазином', exact: true }).click();
  await page.getByLabel('Повідомлення', { exact: true }).fill('Keep my conversation after blocking');
  await page.getByRole('button', { name: 'Надіслати', exact: true }).click();
  await expect(page.getByText('Keep my conversation after blocking', { exact: true })).toBeVisible();

  const staffContext = await browser.newContext({ baseURL: 'http://localhost:18080' });
  try {
    const staff = await staffContext.newPage();
    await staff.goto('/');
    await installStaffSession(staff, headers, { separate: true });
    await staff.goto('/admin?tab=customers');
    await staff.getByLabel('Пошук клієнта', { exact: true }).fill(email);
    await staff.getByRole('button', { name: 'Знайти клієнта', exact: true }).click();
    await staff.locator('.record-list button').filter({ hasText: email }).click();
    await expect(staff.getByRole('button', { name: 'Заблокувати клієнта', exact: true })).toBeDisabled();
    await staff.getByLabel('Причина зміни доступу', { exact: true }).fill('Test access restriction');
    staff.once('dialog', dialog => dialog.accept());
    await staff.getByRole('button', { name: 'Заблокувати клієнта', exact: true }).click();
    await expect(staff.getByRole('button', { name: 'Розблокувати клієнта', exact: true })).toBeVisible();
    await page.reload();
    await expect(page).toHaveURL(/\/auth\?next=/);
    await staff.getByLabel('Причина зміни доступу', { exact: true }).fill('Test access restored');
    staff.once('dialog', dialog => dialog.accept());
    await staff.getByRole('button', { name: 'Розблокувати клієнта', exact: true }).click();
    await expect(staff.getByRole('button', { name: 'Заблокувати клієнта', exact: true })).toBeVisible();
    await expect(staff.getByText('Keep my conversation after blocking', { exact: true })).toBeVisible();
    await staff.evaluate(() => window.scrollTo(0, 0));
    await staff.screenshot({ path: fileURLToPath(new URL('./results/customer-admin-desktop.png', import.meta.url)), fullPage: true });
    await staff.setViewportSize({ width: 390, height: 844 });
    expect(await staff.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    await staff.screenshot({ path: fileURLToPath(new URL('./results/customer-admin-mobile.png', import.meta.url)), fullPage: true });
    expect((await page.request.get('/api/account/me')).status()).toBe(401);
    await page.getByLabel('Електронна пошта', { exact: true }).fill(email);
    await page.getByLabel('Пароль', { exact: true }).fill('Browser-test-password-123');
    await page.getByRole('button', { name: 'Увійти', exact: true }).click();
    await expect(page).toHaveURL(/\/account\?section=chat$/);
    await expect(page.getByText('Keep my conversation after blocking', { exact: true })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Керування категоріями' })).toHaveCount(0);

    const otherTab = await staffContext.newPage();
    await otherTab.goto('/admin');
    await expect(otherTab.getByRole('link', { name: 'Керування категоріями' })).toBeVisible();
    staff.once('dialog', dialog => dialog.accept());
    await staff.getByRole('button', { name: 'ВИХІД', exact: true }).click();
    await expect(otherTab).toHaveURL(/\/admin\/login$/);
    await expect(otherTab.getByRole('link', { name: 'Керування категоріями' })).toHaveCount(0);
  } finally { await staffContext.close(); }
});
