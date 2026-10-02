<script setup>
import { ref } from 'vue';
import { useRouter } from 'vue-router';
import logoImg from './assets/logo.jpg';
import api from './api';
import { checkoutKey } from './checkout';
import {
  cartItems,
  cartCount,
  cartTotal,
  updateQuantity,
  removeFromCart,
  clearCart,
  refreshCartProduct,
} from './cart';

const router = useRouter();
const searchQuery = ref('');
const showCartModal = ref(false);

const handleSearch = () => {
  if (searchQuery.value.trim()) {
    router.push({
      path: '/category/consoles',
      query: { q: searchQuery.value.trim() },
    });
  }
};

// Оформлення замовлення
const checkoutForm = ref({
  first_name: '',
  last_name: '',
  phone: '',
  email: '',
});
const isSubmittingOrder = ref(false);
const orderSuccessMessage = ref('');
const orderErrorMessage = ref('');

const openCart = () => {
  orderSuccessMessage.value = '';
  orderErrorMessage.value = '';
  showCartModal.value = true;
};

const closeCart = () => {
  showCartModal.value = false;
};

const submitOrder = async () => {
  if (isSubmittingOrder.value) return;
  if (!checkoutForm.value.first_name.trim() || !checkoutForm.value.phone.trim()) {
    orderErrorMessage.value = "Будь ласка, вкажіть ваше ім'я та контактний телефон";
    return;
  }
  if (cartItems.value.length === 0) {
    orderErrorMessage.value = 'Кошик порожній';
    return;
  }

  try {
    isSubmittingOrder.value = true;
    orderErrorMessage.value = '';
    const payload = {
      first_name: checkoutForm.value.first_name.trim(),
      last_name: checkoutForm.value.last_name.trim() || '-',
      phone: checkoutForm.value.phone.trim(),
      email: checkoutForm.value.email.trim() || null,
      items: cartItems.value.map((i) => ({
        product_id: i.id,
        quantity: i.quantity,
      })),
    };

    let key = await checkoutKey(payload, false);
    if (!key) {
      const current = await Promise.all(cartItems.value.map((item) => api.get(`/products/${item.id}`)));
      const changes = current.map(({ data }) => refreshCartProduct(data));
      if (changes.some(Boolean)) {
        orderErrorMessage.value = 'Ціна або наявність змінилася. Перевірте кошик перед підтвердженням.';
        return;
      }
      key = await checkoutKey(payload);
    }
    const res = await api.post('/orders', payload, { headers: { 'Idempotency-Key': key } });
    orderSuccessMessage.value = `Дякуємо! Ваше замовлення #${res.data.order_id} на суму ${Number(res.data.total_amount).toFixed(2)} ₴ успішно прийнято! Ми зв'яжемося з вами найближчим часом.`;
    clearCart();
    sessionStorage.removeItem('checkout_attempt');
    checkoutForm.value = { first_name: '', last_name: '', phone: '', email: '' };
  } catch (err) {
    if (err.response && err.response.status < 500) sessionStorage.removeItem('checkout_attempt');
    orderErrorMessage.value =
      'Помилка оформлення: ' + (err.response?.data?.detail || err.message);
  } finally {
    isSubmittingOrder.value = false;
  }
};
</script>

<template>
  <div class="app-layout">
    <!-- Верхня інформаційна стрічка -->
    <div class="top-bar">
      <div class="container top-bar-content">
        <span>ОБМІН ТА ВИКУП СТАРОЇ ТЕХНІКИ | TRADE-IN ГАРАНТІЯ</span>
        <span>СЕРВІСНИЙ ВІДДІЛ: +380 (44) 000-00-00</span>
      </div>
    </div>

    <!-- Головна навігаційна панель -->
    <header class="navbar">
      <div class="container nav-container">
        <!-- Брендинг з логотипом -->
        <router-link to="/" class="logo-wrapper">
          <img :src="logoImg" alt="Логотип PhoenixClub" class="brand-logo" />
          <div class="brand-text">
            PHOENIX<span>CLUB</span>
          </div>
        </router-link>

        <!-- Пошуковий рядок -->
        <form @submit.prevent="handleSearch" class="search-bar">
          <input
            v-model="searchQuery"
            type="text"
            placeholder="Пошук консолей, дисків, аксесуарів..."
          />
          <button type="submit" class="search-btn">ЗНАЙТИ</button>
        </form>

        <!-- Кнопка кошика -->
        <div class="nav-actions">
          <button @click="openCart" class="cart-btn" type="button">
            КОШИК <span class="cart-badge">{{ cartCount }}</span>
          </button>
        </div>
      </div>

      <!-- Меню категорій -->
      <nav class="categories-nav">
        <div class="container cat-nav-container">
          <router-link to="/category/consoles">КОНСОЛІ</router-link>
          <router-link to="/category/games">ІГРИ</router-link>
          <router-link to="/category/accessories">АКСЕСУАРИ</router-link>
          <span class="repair-tab disabled-link" title="Розділ в розробці">
            СЕРВІС ТА РЕМОНТ (СКОРО)
          </span>
        </div>
      </nav>
    </header>

    <!-- Основний вміст -->
    <main class="page-content">
      <router-view />
    </main>

    <!-- Підвал сайту -->
    <footer class="footer">
      <div class="container footer-content">
        <p>© 2026 PHOENIXCLUB. ВСІ ПРАВА ЗАХИЩЕНІ.</p>
        <p class="footer-sub">ОФІЦІЙНИЙ МАГАЗИН ТА СЕРВІСНИЙ ЦЕНТР</p>
      </div>
    </footer>

    <!-- Модальне вікно кошика та швидкого замовлення -->
    <div v-if="showCartModal" class="cart-overlay" @click.self="closeCart">
      <div class="cart-modal">
        <div class="cart-modal-header">
          <h2>ВАШ КОШИК ({{ cartCount }})</h2>
          <button class="cart-close-btn" @click="closeCart">✕</button>
        </div>

        <!-- Успішне оформлення -->
        <div v-if="orderSuccessMessage" class="cart-success-box">
          <div class="success-icon">✓</div>
          <p>{{ orderSuccessMessage }}</p>
          <button class="btn-main-wide" @click="closeCart">ПРОДОВЖИТИ ПОКУПКИ</button>
        </div>

        <!-- Порожній кошик -->
        <div v-else-if="cartItems.length === 0" class="cart-empty-box">
          <p>Ваш кошик наразі порожній.</p>
          <button class="btn-main-wide" @click="closeCart">ПЕРЕЙТИ ДО КАТАЛОГУ</button>
        </div>

        <!-- Список товарів у кошику -->
        <div v-else class="cart-modal-body">
          <div class="cart-items-list">
            <div v-for="item in cartItems" :key="item.id" class="cart-item-row">
              <img
                v-if="item.main_image_url"
                :src="item.main_image_url"
                :alt="item.name"
                class="cart-item-img"
              />
              <div class="cart-item-info">
                <div class="cart-item-title">{{ item.name }}</div>
                <div class="cart-item-price">
                  {{
                    Number(item.discount_price ?? item.price).toFixed(2)
                  }} ₴
                </div>
              </div>
              <div class="cart-item-qty">
                <button
                  type="button"
                  class="qty-btn"
                  @click="updateQuantity(item.id, -1)"
                >
                  -
                </button>
                <span class="qty-num">{{ item.quantity }}</span>
                <button
                  type="button"
                  class="qty-btn"
                  @click="updateQuantity(item.id, 1)"
                >
                  +
                </button>
              </div>
              <button
                type="button"
                class="cart-item-remove"
                @click="removeFromCart(item.id)"
                title="Видалити"
              >
                ✕
              </button>
            </div>
          </div>

          <div class="cart-summary-row">
            <span>ЗАГАЛОМ ДО СПЛАТИ:</span>
            <span class="total-price">{{ cartTotal.toFixed(2) }} ₴</span>
          </div>

          <!-- Форма швидкого замовлення -->
          <div class="checkout-section">
            <h3>ШВИДКЕ ОФОРМЛЕННЯ ЗАМОВЛЕННЯ</h3>
            <p class="checkout-hint">
              Вкажіть ваші контакти, і наш менеджер зв'яжеться для уточнення доставки
            </p>

            <div class="checkout-grid">
              <input
                v-model="checkoutForm.first_name"
                type="text"
                placeholder="Ваше ім'я *"
                required
              />
              <input
                v-model="checkoutForm.last_name"
                type="text"
                placeholder="Прізвище"
              />
              <input
                v-model="checkoutForm.phone"
                type="tel"
                placeholder="Номер телефону (+380...) *"
                required
              />
              <input
                v-model="checkoutForm.email"
                type="email"
                placeholder="Email (необов'язково)"
              />
            </div>

            <p v-if="orderErrorMessage" class="order-err-msg">
              {{ orderErrorMessage }}
            </p>

            <button
              class="btn-checkout"
              :disabled="isSubmittingOrder"
              @click="submitOrder"
            >
              {{ isSubmittingOrder ? 'ОФОРМЛЕННЯ...' : 'ПІДТВЕРДИТИ ЗАМОВЛЕННЯ' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.app-layout {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}

.container {
  max-width: 1280px;
  margin: 0 auto;
  width: 100%;
  padding: 0 20px;
}

.top-bar {
  background-color: #111827;
  color: #d1d5db;
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  padding: 8px 0;
}

.top-bar-content {
  display: flex;
  justify-content: space-between;
}

.navbar {
  background-color: #ffffff;
  border-bottom: 2px solid var(--accent-orange);
  position: sticky;
  top: 0;
  z-index: 100;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.04);
}

.nav-container {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 32px;
  padding: 16px 20px;
}

.logo-wrapper {
  display: flex;
  align-items: center;
  gap: 12px;
}

.brand-logo {
  height: 44px;
  width: 44px;
  object-fit: cover;
  border: 1px solid var(--accent-orange);
}

.brand-text {
  font-size: 1.45rem;
  font-weight: 900;
  letter-spacing: 0.04em;
  color: #111827;
}

.brand-text span {
  color: var(--accent-orange);
}

.search-bar {
  display: flex;
  flex: 1;
  max-width: 580px;
}

.search-bar input {
  width: 100%;
  background-color: #ffffff;
  border: 2px solid #111827;
  border-right: none;
  padding: 10px 14px;
  color: #111827;
  font-size: 0.85rem;
  outline: none;
}

.search-bar input:focus {
  border-color: var(--accent-orange);
}

.search-btn {
  background-color: var(--accent-orange);
  color: #ffffff;
  border: 2px solid var(--accent-orange);
  padding: 0 20px;
  font-weight: 800;
  font-size: 0.75rem;
  letter-spacing: 0.05em;
  cursor: pointer;
}

.search-btn:hover {
  background-color: var(--accent-orange-hover);
  border-color: var(--accent-orange-hover);
}

.cart-btn {
  background-color: #111827;
  color: #ffffff;
  border: 2px solid #111827;
  padding: 9px 18px;
  font-weight: 800;
  font-size: 0.75rem;
  letter-spacing: 0.05em;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 8px;
}

.cart-btn:hover {
  background-color: var(--accent-orange);
  border-color: var(--accent-orange);
}

.cart-badge {
  background: var(--accent-orange);
  color: #ffffff;
  font-size: 0.75rem;
  padding: 2px 7px;
  font-weight: 900;
}

.cart-btn:hover .cart-badge {
  background: #111827;
}

.categories-nav {
  background-color: #f4f4f5;
  border-top: 1px solid var(--border);
}

.cat-nav-container {
  display: flex;
  gap: 32px;
}

.cat-nav-container a {
  padding: 12px 0;
  font-size: 0.8rem;
  font-weight: 800;
  letter-spacing: 0.06em;
  color: #374151;
  position: relative;
}

.cat-nav-container a:hover,
.cat-nav-container a.router-link-active {
  color: #111827;
}

.cat-nav-container a.router-link-active::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  width: 100%;
  height: 3px;
  background-color: var(--accent-orange);
}

.repair-tab {
  color: var(--accent-orange) !important;
}

.disabled-link {
  opacity: 0.5;
  cursor: not-allowed;
  font-size: 0.8rem;
  font-weight: 800;
  letter-spacing: 0.06em;
  padding: 12px 0;
}

.page-content {
  flex: 1;
  max-width: 1280px;
  margin: 0 auto;
  width: 100%;
  padding: 36px 20px;
}

.footer {
  background-color: #111827;
  border-top: 1px solid #1f2937;
  padding: 24px 0;
  color: #9ca3af;
  font-size: 0.75rem;
  letter-spacing: 0.05em;
}

.footer-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.footer-sub {
  color: #6b7280;
  font-weight: 700;
}

/* Модальне вікно кошика */
.cart-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.65);
  display: flex;
  justify-content: flex-end;
  z-index: 1000;
}

.cart-modal {
  background: #ffffff;
  width: 100%;
  max-width: 520px;
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  padding: 24px;
  border-left: 3px solid var(--accent-orange);
}

.cart-modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 2px solid #111827;
  padding-bottom: 16px;
  margin-bottom: 20px;
}

.cart-modal-header h2 {
  font-size: 1.25rem;
  font-weight: 900;
  letter-spacing: 0.02em;
}

.cart-close-btn {
  background: none;
  border: none;
  font-size: 1.4rem;
  cursor: pointer;
  color: #6b7280;
}

.cart-close-btn:hover {
  color: #111827;
}

.cart-empty-box,
.cart-success-box {
  padding: 48px 16px;
  text-align: center;
}

.cart-empty-box p {
  color: #6b7280;
  font-weight: 700;
  margin-bottom: 24px;
}

.cart-success-box .success-icon {
  width: 60px;
  height: 60px;
  background: #ecfdf5;
  color: #059669;
  border-radius: 50% !important;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 2rem;
  font-weight: 900;
  margin: 0 auto 16px auto;
  border: 2px solid #a7f3d0;
}

.cart-success-box p {
  font-weight: 700;
  line-height: 1.5;
  color: #111827;
  margin-bottom: 24px;
}

.btn-main-wide {
  background: #111827;
  color: #ffffff;
  border: none;
  padding: 14px 24px;
  font-weight: 800;
  font-size: 0.8rem;
  letter-spacing: 0.05em;
  cursor: pointer;
  width: 100%;
}

.btn-main-wide:hover {
  background: var(--accent-orange);
}

.cart-items-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 260px;
  overflow-y: auto;
  border-bottom: 1px solid var(--border);
  padding-bottom: 16px;
  margin-bottom: 16px;
}

.cart-item-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 0;
  border-bottom: 1px solid #f3f4f6;
}

.cart-item-img {
  width: 48px;
  height: 48px;
  object-fit: cover;
  border: 1px solid var(--border);
}

.cart-item-info {
  flex: 1;
}

.cart-item-title {
  font-size: 0.85rem;
  font-weight: 800;
  line-height: 1.2;
  color: #111827;
}

.cart-item-price {
  font-size: 0.8rem;
  font-weight: 700;
  color: var(--accent-orange);
  margin-top: 2px;
}

.cart-item-qty {
  display: flex;
  align-items: center;
  border: 1px solid #d1d5db;
}

.qty-btn {
  background: #f3f4f6;
  border: none;
  width: 26px;
  height: 26px;
  font-weight: 900;
  cursor: pointer;
}

.qty-btn:hover {
  background: #e5e7eb;
}

.qty-num {
  padding: 0 8px;
  font-size: 0.8rem;
  font-weight: 800;
}

.cart-item-remove {
  background: none;
  border: none;
  color: #9ca3af;
  font-size: 1rem;
  cursor: pointer;
  padding: 4px;
}

.cart-item-remove:hover {
  color: #dc2626;
}

.cart-summary-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 0.95rem;
  font-weight: 900;
  margin-bottom: 24px;
}

.total-price {
  font-size: 1.35rem;
  color: #111827;
}

.checkout-section {
  border-top: 2px solid var(--border);
  padding-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.checkout-section h3 {
  font-size: 0.9rem;
  font-weight: 900;
  letter-spacing: 0.04em;
  color: #111827;
}

.checkout-hint {
  font-size: 0.75rem;
  color: #6b7280;
  margin-bottom: 6px;
}

.checkout-grid {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.checkout-grid input {
  border: 1px solid #d1d5db;
  padding: 10px 12px;
  font-size: 0.85rem;
  font-family: inherit;
}

.checkout-grid input:focus {
  border-color: var(--accent-orange);
  outline: none;
}

.order-err-msg {
  color: #dc2626;
  font-size: 0.75rem;
  font-weight: 700;
}

.btn-checkout {
  background: var(--accent-orange);
  color: #ffffff;
  border: none;
  padding: 14px;
  font-weight: 900;
  font-size: 0.85rem;
  letter-spacing: 0.05em;
  cursor: pointer;
  margin-top: 8px;
}

.btn-checkout:hover {
  background: var(--accent-orange-hover);
}

.btn-checkout:disabled {
  background: #d1d5db;
  cursor: not-allowed;
}

@media (max-width: 768px) {
  .top-bar-content {
    flex-direction: column;
    align-items: center;
    gap: 4px;
    text-align: center;
  }

  .nav-container {
    flex-wrap: wrap;
    gap: 12px;
    padding: 12px 16px;
  }

  .search-bar {
    order: 3;
    max-width: 100%;
    width: 100%;
  }

  .cat-nav-container {
    flex-wrap: wrap;
    gap: 16px;
    justify-content: center;
  }

  .footer-content {
    flex-direction: column;
    text-align: center;
    gap: 4px;
  }
}
</style>
