import { randomUUID } from 'node:crypto';
import { adminHeaders, installStaffSession } from './admin.mjs';
import { expect, test } from './playwright.mjs';

const gif = Buffer.from('R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7', 'base64');

test('staff edit product data and photos independently, recover a gallery conflict and remove the last photo', async ({ page, request }) => {
  const headers = await adminHeaders(request);
  const [category] = await (await request.get('/api/categories')).json();
  const name = 'Gallery browser ' + randomUUID().slice(0, 8);
  const created = await request.post('/api/admin/products', { headers, multipart: { name, category_id: category.id, price: '12' } });
  expect(created.ok()).toBeTruthy();
  const { product_id: id } = await created.json();
  async function loadProduct() {
    return (await request.get(`/api/products/${id}`)).json();
  }

  try {
    await page.setViewportSize({ width: 390, height: 844 });
    await installStaffSession(page, headers);
    await page.goto('/admin');
    await expect(page.getByRole('columnheader', { name: 'Для зміни цін', exact: true })).toHaveCount(0);
    const row = page.locator('.admin-table tbody tr').filter({ hasText: name });
    await row.getByRole('button', { name: 'Редагувати', exact: true }).click();
    const dialog = page.getByRole('dialog', { name: 'Редагування товару' });
    const gallery = dialog.getByRole('group', { name: 'Фотографії товару' });
    await expect(gallery.getByText('Фотографій ще немає.')).toBeVisible();
    const addPhotos = gallery.getByLabel('Додати фото', { exact: true });
    await addPhotos.setInputFiles([
      { name: 'first.gif', mimeType: 'image/gif', buffer: gif },
      { name: 'second.gif', mimeType: 'image/gif', buffer: gif },
    ]);
    await expect(gallery.locator('img').first()).toHaveJSProperty('naturalWidth', 1);
    await gallery.getByRole('radio', { name: 'Головне фото 2' }).check();
    await dialog.getByLabel('Назва товару').fill(name + ' edited');
    await dialog.getByLabel('Ціна, грн', { exact: true }).fill('14.50');
    await dialog.getByRole('button', { name: 'Зберегти дані товару', exact: true }).click();
    await expect(dialog.getByText('Дані товару збережено.')).toBeVisible();
    const edited = await loadProduct();
    expect(edited).toMatchObject({ name: name + ' edited', images: [] });
    expect(Number(edited.price)).toBe(14.5);
    const savePhotos = gallery.getByRole('button', { name: 'Зберегти фото', exact: true });
    await savePhotos.click();
    await expect(gallery.getByRole('status')).toHaveText('Фотографії збережено.');
    const product = await loadProduct();
    expect(product.images).toHaveLength(2);
    expect(product.main_image_url).toBe(product.images[1].image_url);
    await expect(row.locator('.photo-cell img')).toHaveAttribute('src', product.main_image_url);

    await gallery.getByRole('button', { name: 'Видалити фото 1' }).click();
    const concurrent = await request.put(`/api/admin/products/${id}/images`, { headers, multipart: {
      edit: JSON.stringify({ expected: product.images.map(({ id, is_main }) => ({ id, is_main })),
        keep_ids: product.images.map(image => image.id), main_image_id: product.images[0].id }),
    } });
    expect(concurrent.ok()).toBeTruthy();
    await savePhotos.click();
    await expect(gallery.getByRole('alert')).toContainText('Фотографії вже змінилися');
    await gallery.getByRole('button', { name: 'Оновити галерею й скинути зміни фото' }).click();
    await expect(gallery.getByRole('radio', { name: 'Головне фото 1' })).toBeChecked();
    await expect(gallery.locator('img')).toHaveCount(2);

    // Removing the main photo selects the remaining one, and an empty gallery can be saved too.
    await gallery.getByRole('button', { name: 'Видалити фото 1' }).click();
    await expect(gallery.getByRole('radio', { name: 'Головне фото 1' })).toBeChecked();
    await savePhotos.click();
    await expect(gallery.getByRole('status')).toHaveText('Фотографії збережено.');
    expect((await loadProduct()).main_image_url).toBe(product.images[1].image_url);
    await gallery.getByRole('button', { name: 'Видалити фото 1' }).click();
    await savePhotos.click();
    await expect(gallery.getByRole('status')).toHaveText('Фотографії збережено.');
    await expect(row.locator('.photo-cell')).toContainText('НЕМАЄ');
    expect(await loadProduct()).toMatchObject({ name: name + ' edited', images: [], main_image_url: null });
  } finally {
    expect((await request.delete(`/api/admin/products/${id}`, { headers })).ok()).toBeTruthy();
  }
});
