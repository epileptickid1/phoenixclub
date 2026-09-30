<script setup>
</script>

<template>
  <div class="home">
    <!-- Головний промо-банер -->
    <section class="gamestop-banner">
      <div class="banner-badge">СПЕЦІАЛЬНА ПРОПОЗИЦІЯ</div>
      <h1>ІГРОВЕ ОБЛАДНАННЯ ТА ЕКСПЕРТНИЙ СЕРВІС</h1>
      <p>Оригінальні консолі нового покоління, ліцензійні диски та професійний компонентний ремонт.</p>
      <div class="banner-actions">
        <router-link to="/category/consoles" class="btn-main">ПЕРЕЙТИ ДО КОНСОЛЕЙ</router-link>
      </div>
    </section>

    <!-- Блок категорій -->
    <h2 class="block-title">КАТЕГОРІЇ МАГАЗИНУ</h2>
    
    <div class="category-grid">
      <router-link to="/category/consoles" class="category-block">
        <div class="block-header">ОБЛАДНАННЯ</div>
        <h3>КОНСОЛІ</h3>
        <p>PlayStation 5, Xbox Series X, Nintendo Switch OLED — нові та перевірені вживані пристрої</p>
        <span class="block-link">ДИВИТИСЬ КАТАЛОГ →</span>
      </router-link>

      <router-link to="/category/games" class="category-block">
        <div class="block-header">ДИСКИ ТА КАРТРИДЖІ</div>
        <h3>ІГРИ</h3>
        <p>Свіжі релізи, культова класика та програма швидкого обміну дисків</p>
        <span class="block-link">ДИВИТИСЬ КАТАЛОГ →</span>
      </router-link>

      <router-link to="/category/accessories" class="category-block">
        <div class="block-header">АКСЕСУАРИ ТА ГЕЙМПАДИ</div>
        <h3>АКСЕСУАРИ</h3>
        <p>Бездротові контролери, зарядні станції, фірмові гарнітури та кабелі</p>
        <span class="block-link">ДИВИТИСЬ КАТАЛОГ →</span>
      </router-link>

      <div class="category-block service-block" @click="alert('Зверніться до майстра для діагностики або чистки!')">
        <div class="block-header service-header">СЕРВІСНИЙ ВІДДІЛ</div>
        <h3>ДІАГНОСТИКА ТА РЕМОНТ</h3>
        <p>Очищення від пилу, заміна термопасти та рідкого металу, ремонт стиків і роз'ємів</p>
        <span class="block-link">ДЕТАЛЬНІШЕ ПРО РЕМОНТ →</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.gamestop-banner {
  background: #f4f4f5;
  border: 1px solid var(--border);
  border-left: 8px solid var(--accent-orange);
  padding: 48px 40px;
  margin-bottom: 40px;
}

.banner-badge {
  display: inline-block;
  background-color: var(--accent-orange);
  color: #ffffff;
  font-weight: 900;
  font-size: 0.7rem;
  letter-spacing: 0.08em;
  padding: 4px 10px;
  margin-bottom: 14px;
}

.gamestop-banner h1 {
  font-size: 2.3rem;
  font-weight: 900;
  letter-spacing: -0.02em;
  color: #111827;
  margin-bottom: 12px;
}

.gamestop-banner p {
  color: #4b5563;
  font-size: 1rem;
  max-width: 650px;
  margin-bottom: 26px;
  line-height: 1.5;
}

.btn-main {
  display: inline-block;
  background: #111827;
  color: #ffffff;
  font-weight: 800;
  font-size: 0.8rem;
  letter-spacing: 0.05em;
  padding: 14px 28px;
  transition: background-color 0.15s;
}

.btn-main:hover {
  background: var(--accent-orange);
}

.block-title {
  font-size: 1.15rem;
  font-weight: 900;
  letter-spacing: 0.05em;
  margin-bottom: 20px;
  border-left: 4px solid var(--accent-orange);
  padding-left: 12px;
  color: #111827;
}

.category-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 16px;
}

.category-block {
  background-color: #ffffff;
  border: 1px solid var(--border);
  padding: 24px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  cursor: pointer;
  transition: border-color 0.15s, box-shadow 0.15s;
}

.category-block:hover {
  border-color: var(--accent-orange);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

.block-header {
  font-size: 0.65rem;
  font-weight: 800;
  letter-spacing: 0.08em;
  color: var(--accent-orange);
  margin-bottom: 8px;
}

.category-block h3 {
  font-size: 1.25rem;
  font-weight: 900;
  color: #111827;
  margin-bottom: 8px;
}

.category-block p {
  color: var(--text-muted);
  font-size: 0.85rem;
  line-height: 1.5;
  margin-bottom: 24px;
}

.block-link {
  font-size: 0.75rem;
  font-weight: 800;
  letter-spacing: 0.05em;
  color: #111827;
}

.category-block:hover .block-link {
  color: var(--accent-orange);
}

.service-block {
  border-top: 3px solid var(--accent-orange);
}
</style>