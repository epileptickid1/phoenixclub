import { test } from 'node:test';
import assert from 'node:assert/strict';
import { productChanges } from '../../frontend/src/productFields.js';

test('price-only edits do not overwrite stock that checkout might have changed', () => {
  const original = { name: 'Product', category_id: 1, platform_id: null, price: '20.00', stock: 10, is_used: false };
  assert.deepEqual(productChanges(original, { ...original, price: 15 }), { price: 15 });
  assert.deepEqual(productChanges(original, { ...original, stock: 0 }), { stock: 0 });
  assert.deepEqual(productChanges(original, { ...original, discount_price: '0' }), { discount_price: 0 });
  assert.deepEqual(productChanges({ ...original, platform_id: 2 }, { ...original, platform_id: null }), { platform_id: null });
});
