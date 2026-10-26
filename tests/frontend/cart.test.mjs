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
  const { cartCount } = await import('../../frontend/src/cart.js?invalid');
  assert.equal(cartCount.value, 0);
});

test('zero stock stays unavailable and free discounts remain zero', async () => {
  localStorage.removeItem('phoenixclub_cart');
  const cart = await import('../../frontend/src/cart.js?stock');
  const product = { id: 1, name: 'Test', stock: 0, price: '20', discount_price: '0' };
  cart.addToCart(product);
  assert.equal(cart.cartCount.value, 0);
  cart.addToCart({ ...product, stock: 2 });
  assert.equal(cart.cartTotal.value, 0);
  cart.addToCart({ ...product, stock: 2 }, 20);
  assert.equal(cart.cartCount.value, 2);
  assert.equal(cart.refreshCartProduct({ ...product, stock: 0 }), true);
  cart.updateQuantity(1, 1);
  assert.equal(cart.cartCount.value, 2); // Unavailable items stay visible until explicitly removed.
  cart.removeFromCart(1);
  assert.equal(cart.cartCount.value, 0);
});

test('add feedback reports limits, and quantity changes persist through reload', async () => {
  localStorage.removeItem('phoenixclub_cart');
  const cart = await import('../../frontend/src/cart.js?quantity');
  const p = { id: 12, name: 'Quantity', stock: 3, price: '10', discount_price: null };
  assert.equal(cart.addToCart(p, 2).added, 2);
  assert.equal(cart.addToCart(p, 2).added, 1);
  assert.equal(cart.addToCart(p).added, 0);
  assert.equal(cart.setQuantity(12, 1.5), false);
  assert.equal(cart.setQuantity(12, 0), false);
  assert.equal(cart.setQuantity(12, 2), true);
  const reloaded = await import('../../frontend/src/cart.js?after-auth-navigation');
  assert.equal(reloaded.cartCount.value, 2);
  assert.equal(reloaded.cartTotal.value, 20);
});

test('refreshing reduced stock never silently removes or changes the requested quantity', async () => {
  localStorage.removeItem('phoenixclub_cart');
  const cart = await import('../../frontend/src/cart.js?reduced');
  const p = { id: 3, name: 'Stock change', stock: 4, price: '5' };
  cart.addToCart(p, 4);
  cart.refreshCartProduct({ ...p, stock: 1 });
  assert.equal(cart.cartCount.value, 4);
  assert.equal(cart.addToCart({ ...p, stock: 1 }).added, 0);
  assert.equal(cart.cartCount.value, 4);
  assert.equal(cart.setQuantity(3, 1), true);
  assert.equal(cart.cartCount.value, 1);
});

test('network retry reuses the checkout key; changed basket gets a new key', async () => {
  const { checkoutKey } = await import('../../frontend/src/checkout.js');
  const payload = { items: [{ product_id: 1, quantity: 1 }], first_name: 'Test' };
  assert.equal(await checkoutKey(payload, false), null);
  const key = await checkoutKey(payload);
  assert.equal(await checkoutKey(payload, false), key);
  assert.equal(await checkoutKey(payload), key);
  assert.notEqual(await checkoutKey({ ...payload, items: [] }), key);
  assert.ok(!sessionStorage.getItem('checkout_attempt').includes('first_name'));
});

test('successful checkout removes only purchased quantities and replay cannot clear new additions', async () => {
  localStorage.removeItem('phoenixclub_cart');
  const cart = await import('../../frontend/src/cart.js?confirmation');
  const p = { id: 101, name: 'Pending request', stock: 5, price: '10' };
  cart.addToCart(p, 2);
  const purchased = [{ product_id: 101, quantity: 2 }];
  cart.addToCart(p, 1);
  cart.addToCart({ ...p, id: 102 });
  cart.consumePurchased(purchased, 99901);
  assert.deepEqual(cart.cartItems.value.map((i) => [i.id, i.quantity]), [[101, 1], [102, 1]]);
  cart.consumePurchased(purchased, 99901);
  assert.equal(cart.cartCount.value, 2);
});
