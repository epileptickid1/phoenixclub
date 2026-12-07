import { readFileSync } from 'node:fs';
import { expect } from './playwright.mjs';

const env = Object.fromEntries(readFileSync(new URL('../../.envs/test.env', import.meta.url), 'utf8').split(/\r?\n/)
  .filter(line => line && !line.startsWith('#')).map(line => {
    const index = line.indexOf('='); return [line.slice(0, index), line.slice(index + 1).replace(/^['"]|['"]$/g, '')];
  }));
let credentials;
let expires = 0;

export async function fillStaffLogin(page) {
  await page.getByPlaceholder("Ім'я користувача").fill(env.ADMIN_USERNAME);
  await page.getByPlaceholder('Пароль', { exact: true }).fill(env.TEST_ADMIN_PASSWORD);
}

// Reuse one test-admin session within the single browser worker. This avoids
// exhausting the real login limiter after backend tests, without relaxing it.
export async function adminHeaders(request) {
  if (!credentials || Date.now() >= expires) {
    const response = await request.post('/api/auth/login', { data: { username: env.ADMIN_USERNAME, password: env.TEST_ADMIN_PASSWORD } });
    expect(response.ok()).toBeTruthy();
    credentials = { Authorization: `Bearer ${(await response.json()).access_token}` };
    expires = Date.now() + 5 * 60 * 1000;
  }
  return { ...credentials };
}

// A session used in a logout scenario must be independent of the fixture API session.
export async function installStaffSession(page, headers, { separate = false } = {}) {
  if (!page.url().startsWith('http')) await page.goto('/');
  const origin = new URL(page.url()).origin;
  if (separate) {
    const csrf = await page.request.get(origin + '/api/account/csrf');
    const response = await page.request.post(origin + '/api/auth/login?browser=true', {
      headers: { 'X-CSRF-Token': (await csrf.json()).csrf_token, Origin: origin },
      data: { username: env.ADMIN_USERNAME, password: env.TEST_ADMIN_PASSWORD },
    });
    expect(response.status()).toBe(204);
  } else {
    await page.context().addCookies([{ name: 'phoenix_staff_18080', value: headers.Authorization.slice(7),
      domain: new URL(origin).hostname, path: '/api', httpOnly: true, sameSite: 'Strict' }]);
  }
  await page.evaluate(() => localStorage.setItem('phoenix_staff_login', crypto.randomUUID()));
}
