<script setup>
import logoImg from './assets/logo.jpg';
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
        <div class="search-bar">
          <input type="text" placeholder="Пошук консолей, дисків, аксесуарів..." />
          <button class="search-btn">ЗНАЙТИ</button>
        </div>

        <!-- Кнопка кошика -->
        <div class="nav-actions">
          <button class="cart-btn">
            КОШИК <span class="cart-badge">0</span>
          </button>
        </div>
      </div>

      <!-- Меню категорій -->
      <nav class="categories-nav">
        <div class="container cat-nav-container">
          <router-link to="/category/consoles">КОНСОЛІ</router-link>
          <router-link to="/category/games">ІГРИ</router-link>
          <router-link to="/category/accessories">АКСЕСУАРИ</router-link>
          <a href="#" @click.prevent="alert('Розділ ремонту в розробці!')" class="repair-tab">
            СЕРВІС ТА РЕМОНТ
          </a>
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
</style>