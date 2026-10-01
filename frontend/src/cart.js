import { ref, computed } from 'vue';

const STORAGE_KEY = 'phoenixclub_cart';

function loadCart() {
  try {
    const data = localStorage.getItem(STORAGE_KEY);
    return data ? JSON.parse(data) : [];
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
    const price = item.discount_price ? Number(item.discount_price) : Number(item.price);
    return sum + price * item.quantity;
  }, 0);
});

export function addToCart(product, quantity = 1) {
  const existing = cartItems.value.find((i) => i.id === product.id);
  if (existing) {
    existing.quantity = Math.min(existing.quantity + quantity, product.stock || 99);
  } else {
    cartItems.value.push({
      id: product.id,
      name: product.name,
      price: product.price,
      discount_price: product.discount_price,
      main_image_url: product.main_image_url,
      stock: product.stock,
      quantity: Math.min(quantity, product.stock || 1),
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
    item.quantity = Math.min(newQty, item.stock || 99);
    saveCart(cartItems.value);
  }
}

export function clearCart() {
  cartItems.value = [];
  saveCart(cartItems.value);
}
