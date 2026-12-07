import { test, expect } from './playwright.mjs';

test('Swagger loads locally and executes a real API request through the shop proxy', async ({ page, request, baseURL }) => {
  const external = [];
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin === new URL(baseURL).origin) return route.continue();
    external.push(url.origin);
    return route.abort();
  });

  await page.goto('/docs');
  await expect(page).toHaveURL(/\/api\/docs$/);
  await expect(page.getByRole('heading', { name: /PhoenixClub Shop API/ })).toBeVisible();
  const schema = await (await request.get('/openapi.json')).json();
  expect(schema).toEqual(await (await request.get('/api/openapi.json')).json());
  expect(schema.paths['/api/categories'].post.security).toContainEqual({ StaffBearer: [] });
  expect(schema.components.securitySchemes.StaffBearer).toMatchObject({ type: 'http', scheme: 'bearer' });

  const operation = page.locator('.opblock').filter({ has: page.locator('[data-path="/api/health"]') });
  await operation.locator('.opblock-summary-control').click();
  await operation.getByRole('button', { name: 'Try it out' }).click();
  const [response] = await Promise.all([
    page.waitForResponse(r => new URL(r.url()).pathname === '/api/health'),
    operation.getByRole('button', { name: 'Execute', exact: true }).click(),
  ]);
  expect(response.status()).toBe(200);
  expect(await response.json()).toEqual({ status: 'ok' });
  await expect(operation.locator('.live-responses-table')).toContainText('"ok"');
  expect(external).toEqual([]);
});
