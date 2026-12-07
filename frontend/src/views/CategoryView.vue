<script setup>
import { ref, watch, reactive, computed } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import api from '../api';
import Pagination from '../components/Pagination.vue';
import { addToCart, cartNotice } from '../cart';
import { platforms, platformsError, loadPlatforms } from '../catalog';
import { accountError } from '../account';

const route = useRoute();
const router = useRouter();
const props = defineProps({
  slug: {
    type: String,
    required: true
  }
});

const categories = ref([]);
const products = ref([]);
const loading = ref(true);
const addedIds = ref(new Set());
const page = computed(() => Math.min(1000000, Math.max(1, Number.parseInt(route.query.page, 10) || 1)));
const filters = reactive({ platform_id: '', min_price: '', max_price: '', is_used: '', in_stock: '' });
const filterError = ref('');
const hasFilters = computed(() => Object.keys(filters).some(key => route.query[key] !== undefined));
const total = ref(0);
const error = ref('');
let requestId = 0;

// Fetch categories from API and match by slug-like name
const fetchCategories = async () => {
  try {
    const res = await api.get('/categories');
    categories.value = res.data;
  } catch (err) {
    // Categories will be empty, title falls back to 'КАТАЛОГ'
  }
};

const slugMap = {
  consoles: 'Консолі',
  games: 'Ігри',
  accessories: 'Аксесуари',
};

const currentCategory = computed(() => {
  if (/^[1-9][0-9]*$/.test(props.slug)) return categories.value.find(c => c.id === Number(props.slug)) || null;
  const targetName = slugMap[props.slug];
  if (!targetName) return null;
  return categories.value.find(
    (c) => c.name.toLowerCase() === targetName.toLowerCase()
  ) || null;
});

const pageTitle = computed(() => {
  if (route.query.q) {
    return `ПОШУК: "${route.query.q}"`;
  }
  return currentCategory.value?.name?.toUpperCase() || slugMap[props.slug]?.toUpperCase() || 'КАТАЛОГ';
});

const fetchCategoryProducts = async () => {
  const currentRequest = ++requestId;
  error.value = '';
  try {
    loading.value = true;
    const cat = currentCategory.value;
    if (!cat && !route.query.q && props.slug !== 'all') { products.value = []; total.value = 0; error.value = 'Категорію не знайдено'; return; }
    const params = new URLSearchParams();
    if (cat?.id) params.append('category_id', cat.id);
    params.append('page', page.value);
    if (route.query.q) params.append('q', route.query.q);
    for (const key of Object.keys(filters)) if (route.query[key] !== undefined) params.append(key, route.query[key]);
    const qs = params.toString();
    const url = qs ? `/products?${qs}` : '/products';
    const res = await api.get(url);
    if (currentRequest !== requestId) return;
    products.value = res.data;
    total.value = Number(res.headers['x-total-count']);
  } catch (err) {
    if (currentRequest === requestId) error.value = accountError(err);
  } finally {
    if (currentRequest === requestId) loading.value = false;
  }
};

const handleAddToCart = (product) => {
  if (!addToCart(product).added) return;
  addedIds.value.add(product.id);
  setTimeout(() => {
    addedIds.value.delete(product.id);
  }, 1500);
};

const changePage = (value) => router.push({ query: { ...route.query, page: value } });
function applyFilters() {
  filterError.value = '';
  if (filters.min_price !== '' && filters.max_price !== '' && Number(filters.min_price) > Number(filters.max_price)) {
    filterError.value = 'Мінімальна ціна не може перевищувати максимальну'; return;
  }
  const query = { ...route.query };
  delete query.page;
  for (const [key, value] of Object.entries(filters)) {
    if (value !== '') query[key] = value;
    else delete query[key];
  }
  router.push({ query });
}
function clearFilters() {
  const query = { ...route.query };
  for (const key of ['page', ...Object.keys(filters)]) delete query[key];
  for (const key of Object.keys(filters)) filters[key] = '';
  filterError.value = '';
  router.push({ query });
}

watch(() => route.fullPath, async (_, __, onCleanup) => {
  let stale = false;
  onCleanup(() => { stale = true; requestId++; });
  for (const key of Object.keys(filters)) filters[key] = typeof route.query[key] === 'string' ? route.query[key] : '';
  filterError.value = '';
  await Promise.all([fetchCategories(), loadPlatforms()]);
  if (!stale) fetchCategoryProducts();
}, { immediate: true });
</script>

<template>
  <div class="category-page">
    <div class="header-section">
      <div class="breadcrumbs">
        <router-link to="/">ГОЛОВНА</router-link>
        <span>/</span>
        <span class="active">{{ pageTitle }}</span>
      </div>
      <h1 class="page-title">{{ pageTitle }}</h1>
    </div>

    <div class="catalog-layout">
    <aside class="catalog-filters" aria-label="Фільтри товарів">
      <h2>Фільтри</h2>
      <form @submit.prevent="applyFilters">
        <label>Платформа<select v-model="filters.platform_id"><option value="">Усі платформи</option><option v-for="platform in platforms" :key="platform.id" :value="String(platform.id)">{{ platform.name }}</option></select></label>
        <p v-if="platformsError" role="alert">{{ platformsError }}</p>
        <fieldset><legend>Ціна, ₴</legend><label>Від<input v-model="filters.min_price" type="number" min="0" max="99999999.99" step="0.01" /></label><label>До<input v-model="filters.max_price" type="number" min="0" max="99999999.99" step="0.01" /></label></fieldset>
        <label>Стан<select v-model="filters.is_used"><option value="">Будь-який</option><option value="false">Новий</option><option value="true">Вживаний</option></select></label>
        <label>Наявність<select v-model="filters.in_stock"><option value="">Усі товари</option><option value="true">В наявності</option><option value="false">Немає в наявності</option></select></label>
        <p v-if="filterError" role="alert">{{ filterError }}</p>
        <button type="submit" class="apply-filters" :disabled="loading">Застосувати фільтри</button>
        <button type="button" @click="clearFilters">Скинути фільтри</button>
      </form>
    </aside>
    <div class="catalog-results" :aria-busy="loading">
    <p v-if="cartNotice" role="status">{{ cartNotice }}</p>
    <p v-if="!loading && !error" class="result-count" role="status">Знайдено товарів: {{ total }}</p>
    <div v-if="loading" class="state-message">ЗАВАНТАЖЕННЯ ДАНИХ...</div>
    <div v-else-if="error" role="alert" class="state-message">{{ error }}</div>
    <div v-else-if="products.length === 0" class="state-message">
      {{ hasFilters ? 'За обраними фільтрами товарів немає. Спробуйте змінити умови.' : 'У цій категорії наразі немає товарів.' }}
    </div>

    <div v-else class="products-grid">
      <div v-for="product in products" :key="product.id" class="product-card">
        <!-- Клікабельне титульне фото -->
        <router-link :to="'/product/' + product.id" class="product-image-wrapper">
          <img 
            v-if="product.main_image_url" 
            :src="product.main_image_url" 
            :alt="product.name" 
            class="product-image" 
          />
          <div v-else class="no-image">НЕМАЄ ФОТО</div>
          
          <!-- Збільшений бейдж SALE -->
          <div v-if="product.discount_price != null" class="sale-badge">SALE</div>
        </router-link>

        <!-- Стан товару -->
        <div class="condition-badge">
          <span v-if="product.is_used" class="pre-owned">ВЖИВАНИЙ (Б/В)</span>
          <span v-else class="brand-new">НОВИЙ</span>
        </div>
        
        <!-- Клікабельна назва товару -->
        <h3 class="product-name">
          <router-link :to="'/product/' + product.id">{{ product.name }}</router-link>
        </h3>
        
        <!-- Компактний скорочений опис товару -->
        <p class="desc">{{ product.description || 'Офіційна ліцензійна продукція' }}</p>
        
        <div class="card-bottom">
          <div class="stock-status" :class="{ 'out': product.stock <= 0 }">
            {{ product.stock > 0 ? 'В НАЯВНОСТІ' : 'НЕМАЄ В НАЯВНОСТІ' }}
          </div>
          <div class="price-row">
            <div class="price-box">
              <template v-if="product.discount_price != null">
                <span class="old-price">{{ Number(product.price).toFixed(2) }} ₴</span>
                <span class="price discount">{{ Number(product.discount_price).toFixed(2) }} ₴</span>
              </template>
              <template v-else>
                <span class="price">{{ Number(product.price).toFixed(2) }} ₴</span>
              </template>
            </div>
            <button
              class="buy-btn"
              :disabled="product.stock <= 0"
              @click="handleAddToCart(product)"
            >
              {{ product.stock <= 0 ? 'РОЗПРОДАНО' : (addedIds.has(product.id) ? 'ДОДАНО ✓' : 'ДО КОШИКА') }}
            </button>
          </div>
        </div>
      </div>
    </div>
    <Pagination :page="page" :total="total" :busy="loading" @change="changePage" />
    </div>
    </div>
  </div>
</template>

<style scoped>
.catalog-layout { display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 24px; align-items: start; }
.catalog-results { min-width: 0; }
.catalog-filters { background: #fff; border: 1px solid var(--border); padding: 18px; }
.catalog-filters h2 { font-size: 1.15rem; margin-bottom: 18px; }
.catalog-filters form, .catalog-filters label { display: grid; gap: 8px; }
.catalog-filters form { gap: 18px; }
.catalog-filters label { font-size: .85rem; font-weight: 700; }
.catalog-filters input, .catalog-filters select, .catalog-filters button { min-width: 0; width: 100%; min-height: 44px; padding: 8px; font: inherit; border: 1px solid #76767f; background: white; }
.catalog-filters fieldset { min-width: 0; border: 0; padding: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.catalog-filters legend { margin-bottom: 10px; font-weight: 700; }
.catalog-filters button { cursor: pointer; }
.catalog-filters .apply-filters { background: #222229; color: white; }
.catalog-filters button:disabled { opacity: .6; cursor: wait; }
.catalog-filters [role=alert] { color: #a02121; }
.catalog-filters :focus-visible { outline: 3px solid #156cc4; outline-offset: 2px; }
.result-count { margin-bottom: 16px; }
@media (max-width: 760px) { .catalog-layout { grid-template-columns: 1fr; } .catalog-filters form { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 420px) { .catalog-filters form { grid-template-columns: 1fr; } }
.header-section {
  margin-bottom: 24px;
  border-bottom: 1px solid var(--border);
  padding-bottom: 14px;
}

.breadcrumbs {
  font-size: 0.7rem;
  font-weight: 800;
  letter-spacing: 0.06em;
  color: var(--text-muted);
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
}

.breadcrumbs .active {
  color: var(--accent-orange);
}

.page-title {
  font-size: 1.9rem;
  font-weight: 900;
  letter-spacing: -0.01em;
  color: #111827;
}

.state-message {
  color: var(--text-muted);
  font-size: 0.85rem;
  font-weight: 700;
  letter-spacing: 0.05em;
  padding: 40px 0;
}

.products-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}

.product-card {
  background: #ffffff;
  border: 1px solid var(--border);
  padding: 16px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  transition: border-color 0.15s, box-shadow 0.15s;
}

.product-card:hover {
  border-color: var(--accent-orange);
  box-shadow: 0 4px 10px rgba(0, 0, 0, 0.05);
}

.product-image-wrapper {
  width: 100%;
  height: 220px;
  background-color: #f4f4f5;
  border-bottom: 1px solid var(--border);
  margin-bottom: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  position: relative;
  text-decoration: none;
}

.product-image {
  width: 100%;
  height: 100%;
  object-fit: contain;
  padding: 8px;
  transition: transform 0.2s ease;
}

.product-card:hover .product-image {
  transform: scale(1.03);
}

/* Збільшений бейдж SALE */
.sale-badge {
  position: absolute;
  top: 10px;
  left: 10px;
  background: #dc2626;
  color: #ffffff;
  font-weight: 900;
  font-size: 0.8rem;
  padding: 4px 10px;
  letter-spacing: 0.08em;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.15);
}

.no-image {
  font-size: 0.75rem;
  font-weight: 800;
  color: var(--text-muted);
}

.condition-badge {
  margin-bottom: 10px;
}

.brand-new {
  background-color: #ecfdf5;
  color: #065f46;
  font-size: 0.65rem;
  font-weight: 900;
  letter-spacing: 0.06em;
  padding: 3px 8px;
  border: 1px solid #a7f3d0;
}

.pre-owned {
  background-color: #fff7ed;
  color: #9a3412;
  font-size: 0.65rem;
  font-weight: 900;
  letter-spacing: 0.06em;
  padding: 3px 8px;
  border: 1px solid #fed7aa;
}

.product-name {
  font-size: 1.15rem;
  font-weight: 800;
  line-height: 1.3;
  color: #111827;
  margin-bottom: 8px;
}

.product-name a {
  color: inherit;
  text-decoration: none;
  transition: color 0.15s;
}

.product-name a:hover {
  color: var(--accent-orange);
}

/* Компактний скорочений опис до 2 рядків */
.desc {
  color: var(--text-muted);
  font-size: 0.85rem;
  line-height: 1.4;
  margin-bottom: 20px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-overflow: ellipsis;
  min-height: 2.8em;
}

.card-bottom {
  border-top: 1px solid var(--border);
  padding-top: 14px;
}

.stock-status {
  font-size: 0.7rem;
  font-weight: 800;
  color: #059669;
  letter-spacing: 0.05em;
  margin-bottom: 8px;
}

.stock-status.out {
  color: #dc2626;
}

.price-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.price-box {
  display: flex;
  flex-direction: column;
}

.old-price {
  font-size: 0.8rem;
  color: #9ca3af;
  text-decoration: line-through;
}

.price {
  font-size: 1.35rem;
  font-weight: 900;
  color: #111827;
}

.price.discount {
  color: #dc2626;
}

.buy-btn {
  background-color: var(--accent-orange);
  color: #ffffff;
  border: none;
  padding: 10px 18px;
  font-weight: 900;
  font-size: 0.75rem;
  letter-spacing: 0.05em;
  cursor: pointer;
  transition: background-color 0.15s;
}

.buy-btn:hover {
  background-color: var(--accent-orange-hover);
}

.buy-btn:disabled {
  background-color: #e5e7eb;
  color: #9ca3af;
  cursor: not-allowed;
}

@media (max-width: 640px) {
  .products-grid {
    grid-template-columns: 1fr;
  }

  .page-title {
    font-size: 1.4rem;
  }
}
</style>
