import { test } from 'node:test';
import assert from 'node:assert/strict';
globalThis.localStorage = { getItem() { return null; }, setItem() {} };
const { safeReturn, accountError, customerApi } = await import('../../frontend/src/account.js');
test('authentication return paths reject external and disguised redirects', () => {
  for (const path of ['https://evil.example', '//evil.example', '/\\evil.example', '/account?next=https://evil.example', '/admin']) assert.equal(safeReturn(path), '/account');
  assert.equal(safeReturn('/checkout'), '/checkout');
  assert.equal(safeReturn('/repairs'), '/repairs');
  assert.equal(safeReturn('/account?section=chat'), '/account?section=chat');
});
test('account errors distinguish site configuration from invalid email and password', () => {
  const message = detail => accountError({ response: { data: { detail } } });
  assert.match(message({ code: 'ORIGIN_NOT_ALLOWED' }), /не помилка пошти чи пароля/);
  assert.match(message([{ loc: ['body', 'email'], msg: 'raw email validation' }]), /коректну електронну пошту/);
  assert.match(message([{ loc: ['body', 'password'], msg: 'raw length validation' }]), /12 до 128/);
  assert.match(message('REGISTER_USER_ALREADY_EXISTS'), /уже існує/);
});

test('customer writes use the configured CSRF cookie across tabs and refresh a rejected token once', async t => {
  const adapter = customerApi.defaults.adapter;
  t.after(() => {
    customerApi.defaults.adapter = adapter;
    delete globalThis.document;
  });
  const cookieName = 'phoenix_csrf_18080';
  globalThis.document = { cookie: 'phoenix_csrf=other-shop' };
  const attempts = [];
  let validations = 0;
  let rejection;
  customerApi.defaults.adapter = async config => {
    if (config.url === '/account/csrf') {
      const token = `token-${++validations}`;
      document.cookie = `phoenix_csrf=other-shop; ${cookieName}=${token}`;
      return { config, status: 200, data: { csrf_cookie: cookieName, csrf_token: token } };
    }
    attempts.push(config.headers.get('X-CSRF-Token'));
    if (rejection) {
      const detail = rejection;
      rejection = null;
      throw { config, response: { status: 403, data: { detail } } };
    }
    return { config, status: 200, data: {} };
  };

  await Promise.all([customerApi.post('/first'), customerApi.post('/second')]);
  assert.deepEqual(attempts, ['token-1', 'token-1']);
  assert.equal(validations, 1);

  document.cookie = `phoenix_csrf=other-shop; ${cookieName}=token-from-other-tab`;
  await customerApi.post('/other-tab');
  assert.equal(attempts.at(-1), 'token-from-other-tab');
  assert.equal(validations, 1);

  rejection = 'Refresh the page and try again (CSRF)';
  await customerApi.post('/expired');
  assert.deepEqual(attempts.slice(-2), ['token-from-other-tab', 'token-2']);
  assert.equal(validations, 2);

  rejection = { code: 'ORIGIN_NOT_ALLOWED' };
  await assert.rejects(customerApi.post('/denied'));
  assert.equal(attempts.length, 6);
  assert.equal(validations, 2);
});
