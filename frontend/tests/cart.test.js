import { test } from 'node:test';
import assert from 'node:assert/strict';

function storage() {
  const data = new Map();
  return { getItem: (key) => data.get(key) ?? null, setItem: (key, value) => data.set(key, value), removeItem: (key) => data.delete(key) };
}
globalThis.localStorage = storage();
globalThis.sessionStorage = storage();

test('invalid saved cart cannot break the app', async () => {
  localStorage.setItem('phoenixclub_cart', '{"not":"an array"}');
  const { cartCount } = await import('../src/cart.js?invalid');
  assert.equal(cartCount.value, 0);
});

test('zero stock stays unavailable and free discounts remain zero', async () => {
  localStorage.removeItem('phoenixclub_cart');
  const cart = await import('../src/cart.js?stock');
  const product = { id: 1, name: 'Test', stock: 0, price: '20', discount_price: '0' };
  cart.addToCart(product);
  assert.equal(cart.cartCount.value, 0);
  cart.addToCart({ ...product, stock: 2 });
  assert.equal(cart.cartTotal.value, 0);
  cart.addToCart({ ...product, stock: 2 }, 20);
  assert.equal(cart.cartCount.value, 2);
  assert.equal(cart.refreshCartProduct({ ...product, stock: 0 }), true);
  cart.updateQuantity(1, 1);
  assert.equal(cart.cartCount.value, 0);
});

test('network retry reuses the checkout key; changed basket gets a new key', async () => {
  const { checkoutKey } = await import('../src/checkout.js');
  const payload = { items: [{ product_id: 1, quantity: 1 }], first_name: 'Test' };
  assert.equal(await checkoutKey(payload, false), null);
  const key = await checkoutKey(payload);
  assert.equal(await checkoutKey(payload, false), key);
  assert.equal(await checkoutKey(payload), key);
  assert.notEqual(await checkoutKey({ ...payload, items: [] }), key);
  assert.ok(!sessionStorage.getItem('checkout_attempt').includes('first_name'));
});
