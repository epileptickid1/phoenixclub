import { randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { test, expect } from './playwright.mjs';
import { installStaffSession, adminHeaders, fillStaffLogin } from './admin.mjs';

// No live-shop URLs or credentials: this suite is deliberately fixed to port 18080.

test('cart survives authentication/back; lost order response retries once; owned history and support work', async ({ page, request }) => {
  const headers = await adminHeaders(request);
  const categories = await (await request.get('/api/categories')).json();
  const created = await request.post('/api/admin/products', { headers, multipart: {
    name: `Browser product ${randomUUID()}`, category_id: String(categories[0].id), price: '10', stock: '3',
  } });
  expect(created.ok()).toBeTruthy();
  const productId = (await created.json()).product_id;
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto(`/product/${productId}`);
  await page.getByRole('button', { name: /ДОДАТИ.*КОШИК|ДО КОШИКА/i }).click();
  await page.getByRole('button', { name: /^КОШИК/ }).click();
  await page.getByRole('spinbutton', { name: /Кількість:/ }).fill('2');
  await page.getByRole('spinbutton', { name: /Кількість:/ }).press('Tab');
  await page.getByRole('button', { name: 'ОФОРМИТИ ЗАМОВЛЕННЯ' }).click();
  await expect(page).toHaveURL(/\/auth\?next=/);
  await page.goBack();
  await page.getByRole('button', { name: /^КОШИК/ }).click();
  await expect(page.getByRole('spinbutton', { name: /Кількість:/ })).toHaveValue('2');
  await page.getByRole('button', { name: 'ОФОРМИТИ ЗАМОВЛЕННЯ' }).click();
  await page.getByRole('button', { name: 'Реєстрація', exact: true }).click();
  await page.getByLabel('Електронна пошта', { exact: true }).fill(`browser-${randomUUID()}@example.com`);
  await page.getByLabel('Пароль', { exact: true }).fill('Browser-test-password-123');
  await page.getByRole('button', { name: 'Створити обліковий запис', exact: true }).click();
  await expect(page).toHaveURL(/\/checkout$/);
  await page.getByLabel('Ім’я', { exact: true }).fill('Browser');
  await page.getByLabel('Прізвище', { exact: true }).fill('Customer');
  await page.getByLabel('Телефон', { exact: true }).fill('+380671234567');
  await page.getByRole('button', { name: 'Перейти до доставки' }).click();
  await page.getByRole('combobox', { name: 'Спосіб доставки', exact: true }).selectOption('test-branch');
  await page.getByLabel('Населений пункт', { exact: true }).fill('Test city');
  await page.getByLabel('Номер і адреса відділення / поштомата', { exact: true }).fill('Test branch');
  await page.getByRole('button', { name: 'Перейти до оплати' }).click();
  await page.getByRole('combobox', { name: 'Оплата', exact: true }).selectOption('test-manual');
  await page.getByRole('button', { name: 'Перевірити замовлення' }).click();
  await expect(page.getByRole('heading', { name: 'Разом: 20.00 ₴' })).toBeVisible();
  let intercepted = false;
  let checkoutPayload, checkoutCsrf;
  await page.route('**/api/orders', async (route) => {
    if (!intercepted) {
      intercepted = true;
      checkoutPayload = route.request().postDataJSON();
      checkoutCsrf = route.request().headers()['x-csrf-token'];
      const response = await route.fetch();
      expect(response.ok()).toBeTruthy();
      await route.abort();
    }
    else await route.continue();
  });
  await page.getByRole('button', { name: 'Створити замовлення', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Перевірити результат' })).toBeEnabled();
  await page.reload();
  await page.getByRole('button', { name: 'Перевірити результат' }).click();
  await expect(page.getByRole('heading', { name: /Замовлення #\d+ створено/ })).toBeVisible();
  const orders = await (await page.request.get('/api/account/orders')).json();
  expect(orders).toHaveLength(1);
  expect((await (await request.get(`/api/products/${productId}`)).json()).stock).toBe(1);
  await page.getByRole('link', { name: 'Мої замовлення', exact: true }).click();
  await page.getByRole('button', { name: 'Мої замовлення', exact: true }).click();
  await page.getByRole('button', { name: new RegExp(`#${orders[0].id} ·`) }).click();
  await expect(page.getByText('Browser Customer · +380671234567', { exact: false })).toBeVisible();
  await page.screenshot({ path: fileURLToPath(new URL('./results/account-orders-desktop.png', import.meta.url)), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: fileURLToPath(new URL('./results/account-orders-mobile.png', import.meta.url)), fullPage: true });
  await page.setViewportSize({ width: 1280, height: 900 });
  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Скасувати замовлення до відправлення' }).click();
  await expect(page.getByText(/Виконання: скасовано/)).toBeVisible();
  const secondOrderResponse = await page.request.post('/api/orders', {
    data: checkoutPayload,
    headers: { 'X-CSRF-Token': checkoutCsrf, 'Idempotency-Key': randomUUID() },
  });
  expect(secondOrderResponse.ok()).toBeTruthy();
  const secondOrderId = (await secondOrderResponse.json()).order_id;
  await page.getByRole('button', { name: 'Чат із магазином', exact: true }).click();
  await page.getByLabel('Повідомлення', { exact: true }).fill('Browser customer message');
  await page.getByRole('button', { name: 'Надіслати', exact: true }).click();
  await expect(page.getByText('Browser customer message', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Мої заявки на ремонт', exact: true }).click();
  await page.getByRole('button', { name: 'Подати заявку на ремонт', exact: true }).click();
  await page.getByLabel('Назва пристрою', { exact: true }).fill('Browser Xbox');
  await page.getByLabel('Опишіть несправність', { exact: true }).fill('No video');
  await page.getByRole('button', { name: 'Надіслати заявку', exact: true }).click();
  await expect(page.getByRole('heading', { name: /Ремонт #\d+ · Browser Xbox/ })).toBeVisible();
  const repairs = await (await page.request.get('/api/account/repairs')).json();
  expect((await request.patch(`/api/admin/repairs/${repairs[0].id}`, { headers, data: { status: 'accepted', estimated_cost: '150', revision: 0 } })).ok()).toBeTruthy();
  await page.reload();
  await page.getByRole('button', { name: new RegExp(`#${repairs[0].id} Browser Xbox`) }).click();
  await page.getByRole('button', { name: 'Погоджую вартість 150.00 ₴' }).click();
  await expect(page.getByText(/Погоджено клієнтом/)).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: fileURLToPath(new URL('./results/repair-mobile.png', import.meta.url)), fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.setViewportSize({ width: 1280, height: 900 });
  await installStaffSession(page, headers);
  await page.goto('/admin');
  await expect(page.getByRole('button', { name: 'Категорії', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Керування категоріями', exact: true })).toHaveCount(0);
  const [statistics] = await Promise.all([
    page.waitForResponse(r => new URL(r.url()).pathname === '/api/admin/order-status-summary'),
    page.getByRole('button', { name: 'Замовлення', exact: true }).click(),
  ]);
  expect(statistics.ok()).toBeTruthy();
  const summary = await statistics.json();
  expect(summary.by_status.find(row => row.status === 'скасовано').count).toBeGreaterThan(0);
  const chart = page.getByRole('region', { name: 'Замовлення за статусом виконання' });
  const formatCount = count => new Intl.NumberFormat('uk-UA').format(count);
  await expect(chart.locator('.chart-total strong')).toHaveText(formatCount(summary.total));
  await expect(chart.locator('.status-count')).toHaveText(summary.by_status.map(row => formatCount(row.count)));
  const adminOrder = page.locator('.admin-record').filter({
    has: page.getByRole('button', { name: `#${orders[0].id} · Деталі`, exact: true }),
  });
  const orderStatus = adminOrder.getByRole('combobox', { name: `Статус замовлення #${orders[0].id}` });
  await expect(orderStatus).toHaveValue('скасовано');
  await expect(orderStatus).toBeDisabled();
  const expandOrder = adminOrder.getByRole('button', { name: `#${orders[0].id} · Деталі`, exact: true });
  await expandOrder.click();
  const orderHeading = adminOrder.getByRole('heading', { name: `Замовлення #${orders[0].id}`, exact: true });
  await expect(orderHeading).toBeVisible();
  await expandOrder.click();
  await expect(orderHeading).toHaveCount(0);
  const activeOrder = page.locator('.admin-record').filter({
    has: page.getByRole('button', { name: `#${secondOrderId} · Деталі`, exact: true }),
  });
  const activeOrderStatus = activeOrder.getByRole('combobox', { name: `Статус замовлення #${secondOrderId}` });
  await expect(activeOrder.getByRole('button', { name: /Деталі/ })).toHaveAttribute('aria-expanded', 'false');
  await activeOrderStatus.selectOption('підтверджено');
  await expect(activeOrderStatus).toHaveValue('підтверджено');
  await activeOrderStatus.selectOption('скасовано');
  await expect(activeOrderStatus).toHaveValue('скасовано');
  expect(errors).toEqual([]);
});

test('staff signs in through the form and manages a category independently of checkout', async ({ page, request }) => {
  await page.goto('/admin/categories');
  await expect(page).toHaveURL(/\/admin\/login$/);
  const manage = page.getByRole('button', { name: 'Категорії', exact: true });
  await expect(manage).toHaveCount(0);
  await fillStaffLogin(page);
  await page.getByRole('button', { name: 'УВІЙТИ', exact: true }).click();
  await expect(page).toHaveURL(/\/admin$/);
  await manage.click();
  await expect(page).toHaveURL(/\/admin\?tab=categories$/);
  const categoryName = `Browser category ${randomUUID().slice(0, 8)}`;
  await page.getByLabel('Назва нової категорії').fill(categoryName);
  const [created] = await Promise.all([
    page.waitForResponse(r => r.url().endsWith('/api/categories') && r.request().method() === 'POST'),
    page.getByRole('button', { name: 'Додати', exact: true }).click(),
  ]);
  expect(created.ok()).toBeTruthy();
  const { id } = await created.json();
  const row = page.locator('.category-manager li').filter({ hasText: categoryName });
  let removed = false;
  try {
    await row.getByRole('button', { name: 'Редагувати', exact: true }).click();
    await page.getByLabel('Нова назва категорії').fill(categoryName + ' renamed');
    await page.getByRole('button', { name: 'Зберегти', exact: true }).click();
    await expect(row).toContainText(categoryName + ' renamed');
    await page.goto('/admin/categories');
    await expect(page).toHaveURL(/\/admin\?tab=categories$/);
    await expect(row).toBeVisible();
    await row.getByRole('button', { name: 'Видалити', exact: true }).click();
    await page.getByRole('button', { name: 'Скасувати', exact: true }).click();
    await expect(row).toBeVisible();
    await row.getByRole('button', { name: 'Видалити', exact: true }).click();
    await page.getByRole('button', { name: 'Так, видалити', exact: true }).click();
    await expect(row).toHaveCount(0);
    const categories = await (await request.get('/api/categories')).json();
    expect(categories.some(category => category.id === id)).toBe(false);
    removed = true;
  } finally {
    if (!removed) {
      await request.delete(`/api/categories/${id}`, { headers: await adminHeaders(request) });
    }
  }
});
