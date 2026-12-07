import { test, expect } from './playwright.mjs';
import { installStaffSession, adminHeaders } from './admin.mjs';

test('admin order chart displays labeled counts and recovers from failure and empty data', async ({ page, request }) => {
  const headers = await adminHeaders(request);
  await installStaffSession(page, headers);
  const byStatus = [
    { status: 'новий', count: 6 },
    { status: 'підтверджено', count: 3 },
    { status: 'відправлено', count: 0 },
    { status: 'виконано', count: 1 },
    { status: 'скасовано', count: 2 },
  ];
  let attempts = 0;
  let releaseFirstResponse;
  const firstResponse = new Promise(resolve => { releaseFirstResponse = resolve; });
  await page.route('**/api/admin/order-status-summary', async route => {
    attempts++;
    if (attempts === 1) {
      await firstResponse;
      await route.fulfill({ status: 503 });
    } else if (attempts === 2) {
      await route.fulfill({ json: { total: 0, by_status: byStatus.map(row => ({ ...row, count: 0 })) } });
    } else {
      await route.fulfill({ json: { total: 12, by_status: byStatus } });
    }
  });
  await page.goto('/admin?tab=orders');

  const chart = page.getByRole('region', { name: 'Замовлення за статусом виконання', exact: true });
  try {
    await expect(chart.getByRole('status')).toHaveText('Завантажуємо статистику замовлень…');
  } finally {
    releaseFirstResponse();
  }
  await expect(chart.getByRole('alert')).toHaveText('Не вдалося завантажити статистику замовлень.');
  await chart.getByRole('button', { name: 'Спробувати ще раз', exact: true }).press('Enter');
  await expect(chart.getByRole('status')).toHaveText('Поки немає замовлень.');
  await expect(chart.locator('.chart-total')).toHaveText('Усього за весь час 0');

  await page.getByRole('button', { name: 'КЕРУВАННЯ ТОВАРАМИ', exact: true }).click();
  await expect(chart).toHaveCount(0);
  await page.setViewportSize({ width: 390, height: 840 });
  await page.getByRole('button', { name: 'ЗАМОВЛЕННЯ', exact: true }).click();
  await expect(chart.locator('.chart-total')).toHaveText('Усього за весь час 12');
  await expect(chart.locator('dt')).toHaveText(byStatus.map(row => row.status));
  await expect(chart.locator('.status-count')).toHaveText(byStatus.map(row => String(row.count)));
  expect(await chart.evaluate(element => element.scrollWidth <= element.clientWidth)).toBeTruthy();
  const barWidths = await chart.locator('.bar-fill').evaluateAll(bars => bars.map(bar => bar.getBoundingClientRect().width));
  expect(barWidths[0]).toBeGreaterThan(0);
  expect(barWidths[1]).toBeCloseTo(barWidths[0] / 2, 1);
  expect(barWidths[2]).toBe(0);
});
