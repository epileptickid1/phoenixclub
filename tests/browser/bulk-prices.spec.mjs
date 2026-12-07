import { randomUUID } from 'node:crypto';
import { test, expect } from './playwright.mjs';
import { adminHeaders, installStaffSession } from './admin.mjs';

test('staff previews a bulk price change and confirms the selected products', async ({ page, request }) => {
  const headers = await adminHeaders(request);
  const category = (await (await request.get('/api/categories')).json())[0];
  const name = 'Bulk price ' + randomUUID();
  const product = await request.post('/api/admin/products', { headers, multipart: {
    name, category_id: String(category.id), price: '100.00', discount_price: '80.50', stock: '2',
  } });
  expect(product.ok()).toBeTruthy();
  const id = (await product.json()).product_id;
  try {
    await installStaffSession(page, headers);
    await page.goto('/admin');
    await page.getByRole('checkbox', { name: 'Обрати для зміни цін: ' + name }).check();
    const panel = page.getByRole('region', { name: 'Масова зміна цін' });
    await panel.getByLabel('Зміна, %').fill('-10');
    await panel.getByRole('button', { name: 'Переглянути нові ціни' }).click();
    await expect(panel.getByRole('cell', { name: /90,00.*72,45/ })).toBeVisible();
    const read = async () => (await request.get('/api/products/' + id)).json();
    expect(Number((await read()).price)).toBe(100);
    await panel.getByRole('button', { name: 'Підтвердити зміну цін' }).click();
    await expect(panel).toHaveCount(0);
    const updated = await read();
    expect([Number(updated.price), Number(updated.discount_price), updated.stock]).toEqual([90, 72.45, 2]);
  } finally {
    expect((await request.delete('/api/admin/products/' + id, { headers })).ok()).toBeTruthy();
  }
});
