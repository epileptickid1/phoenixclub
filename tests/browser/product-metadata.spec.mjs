import { randomUUID } from 'node:crypto';
import { test, expect } from './playwright.mjs';
import { adminHeaders } from './admin.mjs';

const descriptionTag = page => page.locator('head meta[name="description"]');
const openGraph = (page, key) => page.locator(`head meta[property="og:${key}"]`);
const twitter = (page, key) => page.locator(`head meta[name="twitter:${key}"]`);

async function expectStoreMetadata(page) {
  await expect(page).toHaveTitle('PhoenixClub — Ігрове обладнання та сервіс');
  await expect(descriptionTag(page)).toHaveAttribute('content', 'PhoenixClub — магазин ігрового обладнання та сервісний центр');
  await expect(page.locator('head [data-product-head]')).toHaveCount(0);
}

async function searchCatalog(page, query) {
  await page.getByPlaceholder('Пошук консолей, дисків, аксесуарів...').fill(query);
  await page.getByRole('button', { name: 'ЗНАЙТИ', exact: true }).click();
  await expect(page).toHaveURL(/\/category\/all\?q=/);
}

test('product HTML and metadata use the selected upload with or without JS', async ({ page, browser, request, baseURL }) => {
  const headers = await adminHeaders(request);
  const [category] = await (await request.get('/api/categories')).json();
  const code = randomUUID().slice(0, 8);
  const name = `Контролер ${code}`;
  const otherName = `Адаптер ${code}`;
  const description = 'Перевірений контролер. Гарантія магазину.';
  const ids = [];
  const createProduct = async (multipart) => {
    const response = await request.post('/api/admin/products', { headers, multipart });
    expect(response.ok()).toBeTruthy();
    const { product_id: id } = await response.json();
    ids.push(id);
    return id;
  };

  try {
    const form = new FormData();
    form.set('category_id', String(category.id));
    form.set('name', name);
    form.set('description', '  Перевірений контролер.\n  Гарантія магазину.  ');
    form.set('price', '10');
    form.set('discount_price', '9.50');
    form.set('stock', '2');
    form.set('specifications', '<b>HDMI</b>');
    form.set('main_image_index', '1');
    const gif = Buffer.from('R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7', 'base64');
    form.append('images', new Blob([gif], { type: 'image/gif' }), 'gallery.gif');
    form.append('images', new Blob([gif], { type: 'image/gif' }), 'primary.gif');
    const id = await createProduct(form);
    const otherId = await createProduct({ category_id: category.id, name: otherName, price: '10', is_used: true, stock: 0 });
    const { images, main_image_url: mainImage } = await (await request.get(`/api/products/${id}`)).json();
    const galleryImage = images.find(image => !image.is_main).image_url;
    const imageUrl = new URL(mainImage, baseURL).href;
    const title = `${name} — PhoenixClub`;
    const canonical = new URL(`/product/${id}`, baseURL).href;

    const raw = await request.get(`/product/${id}/?source=share`, { headers: { Host: 'untrusted.example' } });
    expect(raw.status()).toBe(200);
    const html = await raw.text();
    expect(html).toContain(`<link rel="canonical" href="${canonical}"`);
    expect(html).not.toContain('untrusted.example');
    expect(html).toContain('&lt;b&gt;HDMI&lt;/b&gt;');

    const preview = new URL(baseURL);
    preview.hostname = '127.0.0.1';
    const crawler = await browser.newContext({ baseURL: preview.href, javaScriptEnabled: false, viewport: { width: 390, height: 844 } });
    try {
      const noJs = await crawler.newPage();
      await noJs.goto(`/product/${id}?source=share`);
      await expect(noJs.getByRole('heading', { name, exact: true })).toBeVisible();
      await expect(noJs.getByText('<b>HDMI</b>', { exact: true })).toBeVisible();
      await expect(noJs.locator('.landing-contact')).toHaveAttribute('href', '/account?section=chat');
      await expect(noJs.locator('.landing-contact')).toHaveCSS('position', 'fixed');
      await expect(noJs.locator('.main-img')).toHaveAttribute('src', mainImage);
      await expect(noJs.locator('.main-img')).toHaveJSProperty('naturalWidth', 1);
      await expect(noJs.locator('link[rel="canonical"]')).toHaveAttribute('href', canonical);
      const schema = JSON.parse(await noJs.locator('script[type="application/ld+json"]').textContent());
      expect(schema).toMatchObject({ name, image: [imageUrl], offers: {
        url: canonical, price: '9.50', priceCurrency: 'UAH', availability: 'https://schema.org/InStock',
      } });
      expect(await noJs.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    } finally { await crawler.close(); }
    const robots = await request.get('/robots.txt');
    expect(await robots.text()).toContain(`Sitemap: ${new URL('/sitemap.xml', baseURL).href}`);
    expect(await (await request.get('/sitemap.xml')).text()).toContain(`<loc>${canonical}</loc>`);
    const missing = await request.get('/product/not-available');
    expect(missing.status()).toBe(404);
    expect(await missing.text()).toContain('content="noindex"');
    expect((await page.goto('/product/not-available')).status()).toBe(404);
    await expect(page.getByRole('heading', { name: 'Товар не знайдено' })).toBeVisible();
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', 'noindex');

    await page.goto(`/product/${id}?source=catalog#photo`);
    await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
    await expect(page).toHaveTitle(title);
    await expect(descriptionTag(page)).toHaveAttribute('content', description);
    await expect(openGraph(page, 'title')).toHaveAttribute('content', title);
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', canonical);
    await expect(openGraph(page, 'description')).toHaveAttribute('content', description);
    await expect(openGraph(page, 'url')).toHaveAttribute('content', new URL(`/product/${id}`, baseURL).href);
    await expect(openGraph(page, 'image')).toHaveAttribute('content', imageUrl);
    await expect(openGraph(page, 'image:alt')).toHaveAttribute('content', name);
    await expect(twitter(page, 'card')).toHaveAttribute('content', 'summary_large_image');
    await expect(twitter(page, 'image')).toHaveAttribute('content', imageUrl);
    await expect(page.locator('.main-img')).toHaveAttribute('src', mainImage);
    await expect(page.locator('.main-img')).toHaveJSProperty('naturalWidth', 1);
    await page.locator(`.thumbnails-row img[src="${galleryImage}"]`).click();
    await expect(page.locator('.main-img')).toHaveAttribute('src', galleryImage);
    await expect(openGraph(page, 'image')).toHaveAttribute('content', imageUrl);
    await page.getByRole('button', { name: 'ДОДАТИ В КОШИК' }).click();
    await expect(page.locator('.cart-badge')).toHaveText('1');

    await searchCatalog(page, code);
    await expectStoreMetadata(page);
    await page.goto(preview.href);
    await searchCatalog(page, code);
    await page.getByRole('link', { name: otherName, exact: true }).click();
    await expect(page).toHaveURL(new URL(`/product/${otherId}`, preview).href);
    await expect(page).toHaveTitle(`${otherName} — PhoenixClub`);
    await expect(descriptionTag(page)).toHaveAttribute('content', `${otherName} — вживаний товар у каталозі PhoenixClub.`);
    await expect(openGraph(page, 'image')).toHaveCount(0);
    await expect(twitter(page, 'image')).toHaveCount(0);
    await expect(twitter(page, 'card')).toHaveAttribute('content', 'summary');
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', new URL(`/product/${otherId}`, baseURL).href);
    await expect(page.getByRole('button', { name: 'РОЗПРОДАНО' })).toBeDisabled();

    await page.getByRole('link', { name: 'ГОЛОВНА', exact: true }).click();
    await expect(page).toHaveURL(preview.href);
    await expectStoreMetadata(page);

    await page.goto(`/product/${id}`);
    await page.locator('.landing-contact').click();
    await expect(page).toHaveURL(/\/auth\?next=/);
    expect(new URL(page.url()).searchParams.get('next')).toBe('/account?section=chat');
    await page.getByRole('button', { name: 'Реєстрація', exact: true }).click();
    await page.getByLabel('Електронна пошта', { exact: true }).fill(`landing-${randomUUID()}@example.com`);
    await page.getByLabel('Пароль', { exact: true }).fill('Browser-test-password-123');
    await page.getByRole('button', { name: 'Створити обліковий запис', exact: true }).click();
    await expect(page).toHaveURL(/\/account\?section=chat$/);
    const message = `Питання щодо товару ${code}`;
    await page.getByLabel('Повідомлення', { exact: true }).fill(message);
    await page.getByRole('button', { name: 'Надіслати', exact: true }).click();
    await expect(page.getByText(message, { exact: true })).toBeVisible();
  } finally {
    for (const id of ids) {
      expect((await request.delete(`/api/admin/products/${id}`, { headers })).ok()).toBeTruthy();
    }
  }
});

test('product metadata cancels stale requests and restores defaults on product errors', async ({ page }) => {
  const first = { id: 1, name: 'Перший товар', description: 'Перший опис', price: '10', stock: 1, images: [] };
  const second = { ...first, id: 2, name: 'Другий товар', description: 'Другий опис' };
  const firstApi = `**/api/products/${first.id}`;
  const secondApi = `**/api/products/${second.id}`;
  await page.route('**/api/products?*', route => route.fulfill({
    json: [first, second], headers: { 'X-Total-Count': '2' },
  }));
  await page.route(firstApi, route => route.fulfill({ json: first }));
  await page.route(secondApi, route => route.fulfill({ json: second }));

  await page.goto('/');
  await searchCatalog(page, 'товар');
  await page.getByRole('link', { name: first.name, exact: true }).click();
  await expect(page).toHaveTitle(`${first.name} — PhoenixClub`);
  await searchCatalog(page, 'товар');
  await page.getByRole('link', { name: second.name, exact: true }).click();
  await expect(page).toHaveTitle(`${second.name} — PhoenixClub`);

  // Skip the catalog history entry so both navigations reuse the product view.
  const pending = Promise.withResolvers();
  await page.route(firstApi, route => pending.resolve(route), { times: 1 });
  const canceled = page.waitForEvent('requestfailed', request => new URL(request.url()).pathname === `/api/products/${first.id}`);
  await page.evaluate(() => history.go(-2));
  const delayed = await pending.promise;
  try {
    await expect(page.getByText('ЗАВАНТАЖЕННЯ ТОВАРУ...')).toBeVisible();
    await expectStoreMetadata(page);
    await page.evaluate(() => history.go(2));
    await canceled;
    await expect(page).toHaveTitle(`${second.name} — PhoenixClub`);
    await expect(descriptionTag(page)).toHaveAttribute('content', second.description);
  } finally {
    await delayed.fulfill({ json: first });
  }
  await expect(page).toHaveTitle(`${second.name} — PhoenixClub`);

  for (const status of [404, 500]) {
    await page.route(firstApi, route => route.fulfill({ status, json: { detail: 'Product request failed' } }), { times: 1 });
    await page.evaluate(() => history.go(-2));
    await expect(page.getByText('Не вдалося знайти інформацію про товар')).toBeVisible();
    await expectStoreMetadata(page);
    await page.evaluate(() => history.go(2));
    await expect(page).toHaveTitle(`${second.name} — PhoenixClub`);
  }
});
