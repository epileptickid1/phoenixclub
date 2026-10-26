<script setup>
import { ref, watch, onMounted, computed } from 'vue';
import { useRoute } from 'vue-router';
import api from '../api';
import Pagination from '../components/Pagination.vue';
import { addToCart, cartNotice } from '../cart';

const route = useRoute();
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
const page = ref(1);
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
    if (cat?.id && !route.query.q) params.append('category_id', cat.id);
    params.append('page', page.value);
    if (route.query.q) params.append('q', route.query.q);
    const qs = params.toString();
    const url = qs ? `/products?${qs}` : '/products';
    const res = await api.get(url);
    if (currentRequest !== requestId) return;
    products.value = res.data;
    total.value = Number(res.headers['x-total-count']);
  } catch (err) {
    if (currentRequest === requestId) error.value = 'Не вдалося завантажити товари';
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

const changePage = (value) => { page.value = value; fetchCategoryProducts(); };

watch(() => [props.slug, route.query.q], async () => {
  page.value = 1;
  await fetchCategories();
  fetchCategoryProducts();
});

onMounted(async () => {
  await fetchCategories();
  fetchCategoryProducts();
});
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

    <p v-if="cartNotice" role="status">{{ cartNotice }}</p>
    <div v-if="loading" class="state-message">ЗАВАНТАЖЕННЯ ДАНИХ...</div>
    <div v-else-if="error" role="alert" class="state-message">{{ error }}</div>
    <div v-else-if="products.length === 0" class="state-message">
      У ЦІЙ КАТЕГОРІЇ НАРАЗІ НЕМАЄ ТОВАРІВ.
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
</template>

<style scoped>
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
