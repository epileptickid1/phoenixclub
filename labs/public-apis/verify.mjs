// Run with the main project's existing browser test dependencies.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(new URL('../../frontend/package.json', import.meta.url));
const { chromium } = require('@playwright/test');
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined) });
try {
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const received = page.waitForResponse(response => response.url().endsWith('/api/offers'));
  await page.goto('http://127.0.0.1:18106/');
  const result = await (await received).json();
  assert.ok(result.items.length && result.exchange);
  const rows = page.locator('tbody tr');
  await rows.first().waitFor();
  assert.equal(await rows.count(), result.items.length);
  assert.equal(new URL(await rows.first().getByRole('link').getAttribute('href')).searchParams.get('dealID'), result.items[0].deal);
  await page.getByLabel('Назва гри').fill('no-such-game-4e2f7bb2');
  assert.equal(await rows.count(), 0);
  await page.getByLabel('Назва гри').fill('');
  await page.getByLabel('Сортувати').selectOption('price');
  const prices = (await rows.locator('td:nth-child(2)').allTextContents()).map(Number);
  assert.deepEqual(prices, [...prices].sort((a,b) => a-b));
  assert.deepEqual(errors, []);
  console.log(`OK: ${prices.length} offers, real USD/UAH rate, search, sort and redirect IDs`);
} finally { await browser.close(); }
