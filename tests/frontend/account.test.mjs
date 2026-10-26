import { test } from 'node:test';
import assert from 'node:assert/strict';
globalThis.localStorage = { getItem() { return null; }, setItem() {} };
const { safeReturn } = await import('../../frontend/src/account.js');
test('authentication return paths reject external and disguised redirects', () => {
  for (const path of ['https://evil.example', '//evil.example', '/\\evil.example', '/account?next=https://evil.example', '/admin']) assert.equal(safeReturn(path), '/account');
  assert.equal(safeReturn('/checkout'), '/checkout');
  assert.equal(safeReturn('/repairs'), '/repairs');
});
