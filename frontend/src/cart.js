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

export function addToCart(product, quantity = 1) {
  if (!Number.isInteger(quantity) || quantity <= 0 || product.stock <= 0) return;
  const existing = cartItems.value.find((i) => i.id === product.id);
  if (existing) {
    existing.stock = product.stock;
    existing.price = product.price;
    existing.discount_price = product.discount_price;
    existing.quantity = Math.min(existing.quantity + quantity, product.stock, 100);
  } else {
    cartItems.value.push({
      id: product.id,
      name: product.name,
      price: product.price,
      discount_price: product.discount_price,
      main_image_url: product.main_image_url,
      stock: product.stock,
      quantity: Math.min(quantity, product.stock, 100),
    });
  }
  saveCart(cartItems.value);
}

export function removeFromCart(productId) {
  cartItems.value = cartItems.value.filter((i) => i.id !== productId);
  saveCart(cartItems.value);
}

export function updateQuantity(productId, delta) {
  const item = cartItems.value.find((i) => i.id === productId);
  if (!item) return;

  const newQty = item.quantity + delta;
  if (newQty <= 0) {
    removeFromCart(productId);
  } else {
    if (item.stock <= 0) { removeFromCart(productId); return; }
    item.quantity = Math.min(newQty, item.stock, 100);
    saveCart(cartItems.value);
  }
}

export function clearCart() {
  cartItems.value = [];
  saveCart(cartItems.value);
}

export function refreshCartProduct(product) {
  const item = cartItems.value.find((entry) => entry.id === product.id);
  if (!item) return false;
  const changed = Number(item.discount_price ?? item.price) !== Number(product.discount_price ?? product.price)
    || item.quantity > product.stock;
  Object.assign(item, { price: product.price, discount_price: product.discount_price, stock: product.stock });
  saveCart(cartItems.value);
  return changed;
}
