import { test } from 'node:test';
import assert from 'node:assert/strict';

const storage = new Map();
globalThis.localStorage = {
  getItem: key => storage.get(key) ?? null,
  setItem: (key, value) => storage.set(key, value),
  removeItem: key => storage.delete(key),
};
globalThis.window = new EventTarget();
window.location = { pathname: '/' };
const { default: api } = await import('../../frontend/src/api.js');
const { refreshAdminSession, clearAdminSession, isAdmin } = await import('../../frontend/src/adminSession.js');

test('an in-flight staff validation cannot restore privileges after logout', async () => {
  localStorage.setItem('phoenix_staff_login', 'old-session');
  let finish;
  api.defaults.adapter = config => new Promise(resolve => { finish = () => resolve({ config, data: { is_admin: true }, status: 200 }); });
  const pending = refreshAdminSession();
  await new Promise(resolve => setImmediate(resolve));
  clearAdminSession();
  finish();
  await pending;
  assert.equal(isAdmin.value, false);
  assert.equal(localStorage.getItem('phoenix_staff_login'), null);
});

test('a late 401 cannot remove a newer staff login; current 401 ends the session', async () => {
  let fail;
  api.defaults.adapter = config => new Promise((resolve, reject) => { fail = () => reject({ config, response: { status: 401 } }); });
  localStorage.setItem('phoenix_staff_login', 'old-session');
  const pending = api.get('/admin/session').catch(() => {});
  await new Promise(resolve => setImmediate(resolve));
  localStorage.setItem('phoenix_staff_login', 'new-session');
  fail(); await pending;
  assert.equal(localStorage.getItem('phoenix_staff_login'), 'new-session');
  let ended = false;
  window.addEventListener('admin-session-ended', () => { ended = true; }, { once: true });
  const current = api.get('/admin/session').catch(() => {});
  await new Promise(resolve => setImmediate(resolve));
  fail(); await current;
  assert.equal(localStorage.getItem('phoenix_staff_login'), null);
  assert.equal(ended, true);
});
