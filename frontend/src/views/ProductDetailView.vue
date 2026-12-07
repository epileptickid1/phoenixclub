<script setup>
import { ref, watch } from 'vue';
import api from '../api';
import { STORE_CHAT_PATH } from '../account';
import { addToCart, cartNotice } from '../cart';
import { applyProductMetadata, productMetadata, resetProductMetadata, takeInitialProduct } from '../productMetadata';

const props = defineProps({
  id: { type: String, required: true },
});
const product = ref(null);
const activeImageUrl = ref('');
const loading = ref(true);
const error = ref('');
const isAdded = ref(false);

const handleAddToCart = () => {
  if (product.value) {
    if (!addToCart(product.value).added) return;
    isAdded.value = true;
    setTimeout(() => {
      isAdded.value = false;
    }, 1500);
  }
};

const fetchProduct = async (id, _, onCleanup) => {
  const controller = new AbortController();
  onCleanup(() => {
    controller.abort();
    resetProductMetadata();
  });

  product.value = null;
  loading.value = true;
  error.value = '';
  activeImageUrl.value = '';
  isAdded.value = false;
  try {
    const initial = takeInitialProduct(id);
    const { data, headers } = initial
      ? { data: initial.product }
      : await api.get(`/products/${encodeURIComponent(id)}`, { signal: controller.signal });
    if (controller.signal.aborted) return;
    product.value = data;
    activeImageUrl.value = data.main_image_url?.trim() || data.images?.[0]?.image_url?.trim() || '';
    applyProductMetadata(initial?.metadata || productMetadata(data, headers?.['x-phoenix-product-url']));
  } catch (err) {
    if (controller.signal.aborted) return;
    error.value = 'Не вдалося знайти інформацію про товар';
    console.error(err);
  } finally {
    if (!controller.signal.aborted) loading.value = false;
  }
};

const selectImage = (url) => {
  activeImageUrl.value = url;
};

watch(() => props.id, fetchProduct, { immediate: true });
</script>

<template>
    <div class="product-page">
        <div v-if="loading" class="state-msg">ЗАВАНТАЖЕННЯ ТОВАРУ...</div>
        <div v-else-if="error" class="state-msg error">{{ error }}</div>
        <div v-else-if="product" class="product-container product-landing container-xl px-0">

            <div class="breadcrumbs">
                <router-link to="/">ГОЛОВНА</router-link>
                <span>/</span>
                <span class="active">{{ product.name }}</span>
            </div>

            <div class="product-layout row gy-4 gx-lg-5">

                <div class="gallery-section col-lg-6">
                    <div class="main-image-frame">
                        <img v-if="activeImageUrl"
                             :src="activeImageUrl"
                             :alt="product.name"
                             class="main-img" />
                        <div v-else class="no-img">НЕМАЄ ФОТО</div>

                        <div v-if="product.discount_price != null" class="sale-badge">SALE</div>
                    </div>

                    
                    <div v-if="product.images && product.images.length > 1" class="thumbnails-row">
                        <button v-for="img in product.images"
                             :key="img.id"
                             type="button"
                             class="thumb-box"
                             :class="{ active: activeImageUrl === img.image_url }"
                             :aria-pressed="activeImageUrl === img.image_url"
                             @click="selectImage(img.image_url)">
                            <img :src="img.image_url" :alt="`Фото товару ${product.name}`" />
                        </button>
                    </div>
                </div>

                <div class="info-section col-lg-6">
                    <div class="condition-badge">
                        <span v-if="product.is_used" class="pre-owned">ВЖИВАНИЙ (Б/В)</span>
                        <span v-else class="brand-new">НОВИЙ</span>
                    </div>

                    <h1 class="product-title">{{ product.name }}</h1>

                    <div class="stock-status" :class="{ out: product.stock <= 0 }">
                        {{ product.stock > 0 ? 'В НАЯВНОСТІ' : 'НЕМАЄ В НАЯВНОСТІ' }}
                    </div>

                    <div class="price-box">
                        <template v-if="product.discount_price != null">
                            <span class="old-price">{{ Number(product.price).toFixed(2) }} ₴</span>
                            <span class="main-price discount">{{ Number(product.discount_price).toFixed(2) }} ₴</span>
                        </template>
                        <template v-else>
                            <span class="main-price">{{ Number(product.price).toFixed(2) }} ₴</span>
                        </template>
                    </div>

                    <div class="actions-row">
                        <button class="buy-btn" :disabled="product.stock <= 0" @click="handleAddToCart">
                            {{ product.stock > 0 ? (isAdded ? 'ДОДАНО В КОШИК ✓' : 'ДОДАТИ В КОШИК') : 'РОЗПРОДАНО' }}
                        </button>
                    </div>

                    <p v-if="cartNotice" role="status">{{ cartNotice }}</p>
                    <div class="description-block">
                        <h2>ОПИС ТОВАРУ</h2>
                        <p class="description-text">
                            {{ product.description || 'Опис відсутній для цього товару.' }}
                        </p>
                    </div>

                    <div v-if="product.specifications" class="specs-block">
                        <h2>ТЕХНІЧНІ ХАРАКТЕРИСТИКИ</h2>
                        <pre class="specs-text">{{ product.specifications }}</pre>
                    </div>
                </div>
            </div>

            <router-link class="landing-contact" :to="STORE_CHAT_PATH">Чат із магазином</router-link>
        </div>
    </div>
</template>

<style scoped>
.product-page {
  max-width: 1200px;
  margin: 0 auto;
}

.breadcrumbs {
  font-size: 0.75rem;
  font-weight: 800;
  letter-spacing: 0.05em;
  color: var(--text-muted);
  display: flex;
  gap: 8px;
  margin-bottom: 24px;
}

.breadcrumbs .active {
  color: var(--accent-orange);
}

.gallery-section {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.main-image-frame {
  width: 100%;
  height: 480px;
  background-color: #f4f4f5;
  border: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
}

.main-img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  padding: 16px;
}

.no-img {
  font-size: 0.9rem;
  font-weight: 800;
  color: var(--text-muted);
}

.sale-badge {
  position: absolute;
  top: 14px;
  left: 14px;
  background: #dc2626;
  color: #ffffff;
  font-weight: 900;
  font-size: 0.85rem;
  padding: 6px 12px;
  letter-spacing: 0.08em;
}

.thumbnails-row {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.thumb-box {
  width: 80px;
  height: 80px;
  background-color: #f4f4f5;
  border: 2px solid var(--border);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

.thumb-box img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.thumb-box.active {
  border-color: var(--accent-orange);
}


.info-section {
  display: flex;
  flex-direction: column;
}

.condition-badge {
  margin-bottom: 12px;
}

.brand-new {
  background-color: #ecfdf5;
  color: #065f46;
  font-size: 0.7rem;
  font-weight: 900;
  letter-spacing: 0.06em;
  padding: 4px 10px;
  border: 1px solid #a7f3d0;
}

.pre-owned {
  background-color: #fff7ed;
  color: #9a3412;
  font-size: 0.7rem;
  font-weight: 900;
  letter-spacing: 0.06em;
  padding: 4px 10px;
  border: 1px solid #fed7aa;
}

.product-title {
  font-size: 2rem;
  font-weight: 900;
  letter-spacing: -0.02em;
  color: #111827;
  margin-bottom: 12px;
  line-height: 1.2;
}

.stock-status {
  font-size: 0.75rem;
  font-weight: 800;
  letter-spacing: 0.06em;
  color: #059669;
  margin-bottom: 20px;
}

.stock-status.out {
  color: #dc2626;
}

.price-box {
  background-color: #f9fafb;
  border: 1px solid var(--border);
  padding: 20px;
  display: flex;
  flex-direction: column;
  margin-bottom: 24px;
}

.old-price {
  font-size: 0.95rem;
  color: #9ca3af;
  text-decoration: line-through;
  margin-bottom: 2px;
}

.main-price {
  font-size: 2.2rem;
  font-weight: 900;
  color: #111827;
}

.main-price.discount {
  color: #dc2626;
}

.actions-row {
  margin-bottom: 32px;
}

.buy-btn {
  width: 100%;
  background-color: var(--accent-orange);
  color: #ffffff;
  border: none;
  padding: 16px;
  font-size: 0.95rem;
  font-weight: 900;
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

.description-block, .specs-block {
  border-top: 1px solid var(--border);
  padding-top: 20px;
  margin-top: 16px;
}

h2 {
  font-size: 0.85rem;
  font-weight: 900;
  letter-spacing: 0.05em;
  color: #111827;
  margin-bottom: 10px;
}

.description-text {
  color: #4b5563;
  font-size: 0.95rem;
  line-height: 1.6;
  white-space: pre-line;
}

.specs-text {
  font-family: inherit;
  color: #4b5563;
  font-size: 0.9rem;
  line-height: 1.6;
  white-space: pre-wrap;
  background: #f9fafb;
  border: 1px solid var(--border);
  padding: 14px;
}

.state-msg {
  padding: 60px 0;
  font-weight: 800;
  color: var(--text-muted);
  text-align: center;
}

.state-msg.error {
  color: #dc2626;
}

@media (max-width: 600px) {
  .main-image-frame { height: min(380px, 85vw); }
}
</style>
