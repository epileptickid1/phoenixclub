import { ref, computed } from 'vue';

const STORAGE_KEY = 'phoenixclub_cart';

function loadCart() {
  try {
    const data = localStorage.getItem(STORAGE_KEY);
    const parsed = data ? JSON.parse(data) : [];
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item) => item && Number.isInteger(item.id) && item.id > 0
      && Number.isInteger(item.quantity) && item.quantity > 0 && item.quantity <= 100
      && Number.isInteger(item.stock) && item.stock >= 0
      && Number.isFinite(Number(item.price)) && Number(item.price) >= 0
      && (item.discount_price == null || (Number.isFinite(Number(item.discount_price)) && Number(item.discount_price) >= 0)));
  } catch {
    return [];
  }
}

function saveCart(items) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
  } catch (err) {
    console.error('Не вдалося зберегти кошик:', err);
  }
}

export const cartItems = ref(loadCart());

export const cartCount = computed(() => {
  return cartItems.value.reduce((sum, item) => sum + item.quantity, 0);
});

export const cartTotal = computed(() => {
  return cartItems.value.reduce((sum, item) => {
    const price = Number(item.discount_price ?? item.price);
    return sum + price * item.quantity;
  }, 0);
});

export const cartNotice = ref('');

export function addToCart(product, quantity = 1) {
  if (!product || !Number.isInteger(product.id) || product.id <= 0 || !Number.isInteger(product.stock)
      || !Number.isInteger(quantity) || quantity <= 0 || product.stock <= 0) {
    cartNotice.value = 'Цей товар наразі недоступний.';
    return { added: 0, reason: 'unavailable' };
  }
  const existing = cartItems.value.find((i) => i.id === product.id);
  const previousQuantity = existing?.quantity ?? 0;
  const added = Math.max(0, Math.min(quantity, product.stock - previousQuantity, 100 - previousQuantity));
  const snapshot = { id: product.id, name: product.name, price: product.price,
    discount_price: product.discount_price, main_image_url: product.main_image_url, stock: product.stock };
  if (existing) Object.assign(existing, snapshot, { quantity: previousQuantity + added });
  else if (added) cartItems.value.push({ ...snapshot, quantity: added });
  saveCart(cartItems.value);
  cartNotice.value = added ? `Додано до кошика: ${added} шт.` : 'Уся доступна кількість уже в кошику.';
  return { added, reason: added ? 'added' : 'limit' };
}

export function setQuantity(productId, quantity) {
  const item = cartItems.value.find((i) => i.id === productId);
  if (!item || !Number.isInteger(quantity) || quantity < 1 || quantity > Math.min(item.stock, 100)) {
    cartNotice.value = 'Оберіть цілу кількість у межах залишку. Для видалення скористайтеся кнопкою видалення.';
    return false;
  }
  item.quantity = quantity;
  saveCart(cartItems.value);
  cartNotice.value = '';
  return true;
}

export function removeFromCart(productId) {
  cartItems.value = cartItems.value.filter((i) => i.id !== productId);
  saveCart(cartItems.value);
}

export function updateQuantity(productId, delta) {
  const item = cartItems.value.find((i) => i.id === productId);
  if (!item || !Number.isInteger(delta)) return false;
  return setQuantity(productId, item.quantity + delta);
}

export function clearCart() {
  cartItems.value = [];
  saveCart(cartItems.value);
}

export function consumePurchased(items, orderId) {
  // Replayed successful responses must not remove a later purchase from the cart.
  let completed = [];
  try { completed = JSON.parse(localStorage.getItem('phoenix_completed_orders') || '[]'); } catch { /* recover */ }
  if (!Array.isArray(completed)) completed = [];
  if (completed.includes(orderId)) return;
  const purchased = new Map(items.map((item) => [item.product_id, item.quantity]));
  cartItems.value = loadCart().map((item) => ({ ...item, quantity: Math.max(0, item.quantity - (purchased.get(item.id) || 0)) })).filter((item) => item.quantity > 0);
  saveCart(cartItems.value);
  localStorage.setItem('phoenix_completed_orders', JSON.stringify([...completed, orderId].slice(-100)));
}

export function refreshCartProduct(product) {
  const item = cartItems.value.find((entry) => entry.id === product.id);
  if (!item) return false;
  const changed = Number(item.discount_price ?? item.price) !== Number(product.discount_price ?? product.price)
    || item.quantity > product.stock;
  Object.assign(item, { name: product.name ?? item.name, main_image_url: product.main_image_url, price: product.price, discount_price: product.discount_price, stock: product.stock });
  saveCart(cartItems.value);
  return changed;
}

// A second tab may update the basket during sign-in. Synchronize without clearing it.
if (typeof window !== 'undefined') {
  window.addEventListener('storage', (event) => {
    if (event.key === STORAGE_KEY) cartItems.value = loadCart();
  });
}
