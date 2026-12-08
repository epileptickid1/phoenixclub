<script setup>
import { computed, ref, onMounted, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import api from '../api';
import Pagination from '../components/Pagination.vue';
import ProductFields from '../components/ProductFields.vue';
import ProductGalleryEditor from '../components/ProductGalleryEditor.vue';
import { categories, loadCategories } from '../catalog';
import { productChanges } from '../productFields';
import AdminOrders from '../components/AdminOrders.vue';
import AdminAuditLog from '../components/AdminAuditLog.vue';
import PlatformManager from '../components/PlatformManager.vue';
import CustomerManager from '../components/CustomerManager.vue';
import AdminSupportView from './AdminSupportView.vue';
import CategoryManagementView from './CategoryManagementView.vue';
import { clearAdminSession } from '../adminSession';

const router = useRouter();
const route = useRoute();
const navigation = [
  { label: 'Каталог', items: [['manage-products', 'Товари'], ['add-product', 'Додати товар'], ['categories', 'Категорії'], ['platforms', 'Платформи']] },
  { label: 'Обслуговування', items: [['orders', 'Замовлення'], ['repairs', 'Ремонти'], ['customers', 'Клієнти'], ['chat', 'Чат із клієнтами']] },
  { label: 'Адміністрування', items: [['audit', 'Журнал дій']] },
];
const tabs = navigation.flatMap(group => group.items.map(([tab]) => tab));
const currentTab = computed({
  get: () => tabs.includes(route.query.tab) ? route.query.tab : 'manage-products',
  set: tab => router.push({ path: '/admin', query: { tab } }),
});
const fileInputRef = ref(null);

const savingEdit = ref(false);
const productsList = ref([]);
const loadingProducts = ref(false);
const productPage = ref(1);
const productTotal = ref(0);

// Форма додавання товару
const form = ref({
  name: '',
  description: '',
  specifications: '',
  price: '',
  discount_price: '',
  category_id: null,
  platform_id: null,
  stock: 1,
  is_used: false,
});

// Стан редагування окремого товару
const editingProduct = ref(null);
const originalProduct = ref(null);
const galleryBusy = ref(false);
const galleryDirty = ref(false);
const fieldsSaved = ref(false);
const editError = ref('');

const uploadedImages = ref([]);
const mainImageIndex = ref(0);
const isSubmitting = ref(false);
const statusMessage = ref('');
const errorMessage = ref('');

watch(categories, (available) => {
  if (!available.some(category => category.id === form.value.category_id)) {
    form.value.category_id = available[0]?.id ?? null;
  }
}, { immediate: true });

const loadProducts = async () => {
  try {
    loadingProducts.value = true;
    const res = await api.get('/products', { params: { page: productPage.value } });
    productsList.value = res.data;
    productTotal.value = Number(res.headers['x-total-count']);
    if (productPage.value > 1 && !res.data.length) { productPage.value--; return loadProducts(); }
  } catch (err) {
    console.error('Помилка завантаження списку товарів:', err);
  } finally {
    loadingProducts.value = false;
  }
};

const changeProductPage = (value) => { productPage.value = value; loadProducts(); };
onMounted(() => {
  loadCategories();
  loadProducts();
});

const onFilesSelected = (event) => {
  const files = Array.from(event.target.files);
  if (!files.length) return;

  files.forEach((file) => {
    const reader = new FileReader();
    reader.onload = (e) => {
      uploadedImages.value.push({
        file: file,
        preview: e.target.result
      });
    };
    reader.readAsDataURL(file);
  });

  if (fileInputRef.value) {
    fileInputRef.value.value = '';
  }
};

const setMainImage = (index) => {
  mainImageIndex.value = index;
};

const removeImage = (index) => {
  uploadedImages.value.splice(index, 1);
  if (mainImageIndex.value >= uploadedImages.value.length) {
    mainImageIndex.value = Math.max(0, uploadedImages.value.length - 1);
  }
};

const handleLogout = async () => {
  if (!window.confirm('Вийти з панелі адміністратора? Обліковий запис покупця залишиться окремим.')) return;
  try {
    await api.post('/auth/logout');
    clearAdminSession();
    await router.push('/');
  } catch { errorMessage.value = 'Не вдалося завершити сеанс. Перевірте з’єднання та повторіть вихід.'; }
};

// Створення товару
const submitProduct = async () => {
  try {
    isSubmitting.value = true;
    statusMessage.value = '';
    errorMessage.value = '';

    const formData = new FormData();
    formData.append('name', form.value.name);
    formData.append('description', form.value.description || '');
    formData.append('specifications', form.value.specifications || '');
    formData.append('price', form.value.price);
    if (form.value.discount_price !== '' && form.value.discount_price != null) {
      formData.append('discount_price', form.value.discount_price);
    }
    formData.append('stock', form.value.stock);
    if (form.value.platform_id != null) formData.append('platform_id', form.value.platform_id);
    formData.append('category_id', form.value.category_id);
    formData.append('is_used', form.value.is_used);
    formData.append('main_image_index', mainImageIndex.value);

    uploadedImages.value.forEach((item) => {
      formData.append('images', item.file);
    });

    await api.post('/admin/products', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      }
    });

    statusMessage.value = 'Товар успішно додано до каталогу!';
    form.value.name = '';
    form.value.description = '';
    form.value.specifications = '';
    form.value.price = '';
    form.value.discount_price = '';
    form.value.is_used = false;
    form.value.stock = 1;
    form.value.platform_id = null;
    uploadedImages.value = [];
    mainImageIndex.value = 0;
    loadProducts();
  } catch (err) {
    console.error(err);
    errorMessage.value = 'Помилка збереження товару: ' + (err.response?.data?.detail || err.message);
  } finally {
    isSubmitting.value = false;
  }
};

// Відкриття редагування товару
const openEditModal = (product) => {
  editError.value = '';
  fieldsSaved.value = false;
  galleryBusy.value = false;
  galleryDirty.value = false;
  originalProduct.value = { ...product };
  editingProduct.value = {
    id: product.id,
    name: product.name,
    category_id: product.category_id,
    platform_id: product.platform_id,
    description: product.description,
    specifications: product.specifications,
    price: product.price,
    discount_price: product.discount_price ?? null,
    stock: product.stock,
    is_used: product.is_used
  };
};

function updateProductPhotos(gallery) {
  Object.assign(originalProduct.value, gallery);
  const row = productsList.value.find(item => item.id === originalProduct.value.id);
  if (row) Object.assign(row, gallery);
}

function closeEditModal() {
  if (!savingEdit.value && !galleryBusy.value) editingProduct.value = null;
}

const saveProductEdit = async () => {
  if (savingEdit.value || galleryBusy.value) return;
  savingEdit.value = true;
  editError.value = '';
  try {
    const changes = productChanges(originalProduct.value, editingProduct.value);
    if (Object.keys(changes).length) {
      await api.put(`/admin/products/${editingProduct.value.id}`, changes);
      Object.assign(originalProduct.value, changes);
    }
    if (galleryDirty.value) fieldsSaved.value = true;
    else editingProduct.value = null;
    await loadProducts();
  } catch (err) {
    editError.value = err.response?.data?.detail || 'Не вдалося зберегти дані товару';
  } finally { savingEdit.value = false; }
};

// Видалення товару
const deleteProduct = async (id) => {
  if (!confirm('Ви дійсно бажаєте видалити цей товар назавжди?')) return;
  try {
    await api.delete(`/admin/products/${id}`);
    loadProducts();
  } catch (err) {
    statusMessage.value = '';
    errorMessage.value = err.response?.data?.detail || 'Помилка при видаленні товару';
  }
};
</script>

<template>
  <section class="workspace" aria-labelledby="admin-title">
    <header class="workspace-header">
      <h1 id="admin-title">Панель адміністратора</h1>
      <button type="button" class="workspace-secondary" @click="handleLogout">Вийти з панелі</button>
    </header>

    <div class="workspace-layout">
      <nav class="workspace-sidebar workspace-nav" aria-label="Розділи панелі адміністратора">
        <div v-for="group in navigation" :key="group.label" class="workspace-nav-group">
          <p class="workspace-nav-heading">{{ group.label }}</p>
          <button v-for="[tab, label] in group.items" :key="tab" type="button"
            :aria-current="currentTab === tab ? 'page' : undefined" @click="currentTab = tab">{{ label }}</button>
        </div>
      </nav>
      <div class="workspace-content">
        <p v-if="errorMessage" role="alert" class="error-message">{{ errorMessage }}</p>
        <AdminSupportView v-if="['repairs', 'chat'].includes(currentTab)" :key="currentTab" :mode="currentTab" embedded />
        <PlatformManager v-if="currentTab === 'platforms'" />
        <CategoryManagementView v-if="currentTab === 'categories'" />
        <CustomerManager v-if="currentTab === 'customers'" />
        <AdminAuditLog v-if="currentTab === 'audit'" />

        <!-- ВКЛАДКА 1: Керування товарами -->
        <div v-if="currentTab === 'manage-products'" class="tab-content">
          <h2 class="admin-section-title">Товари</h2>
          <Pagination :page="productPage" :total="productTotal" :busy="loadingProducts" @change="changeProductPage" />
          <div v-if="loadingProducts" class="empty-state" role="status">Завантажуємо товари…</div>
          <div v-else-if="productsList.length === 0" class="empty-state">У каталозі поки немає жодного товару.</div>

          <div v-else class="table-responsive">
            <table class="admin-table">
              <thead>
                <tr>
                  <th scope="col">Фото</th>
                  <th scope="col">Назва</th>
                  <th scope="col">Категорія</th>
                  <th scope="col">Ціна</th>
                  <th scope="col">Кількість</th>
                  <th scope="col">Дії</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in productsList" :key="item.id">
                  <td class="photo-cell">
                    <img
                      v-if="item.main_image_url"
                      :src="item.main_image_url"
                      class="thumb-img"
                    />
                    <span v-else class="no-img-badge">НЕМАЄ</span>
                  </td>
                  <td>
                    <strong>{{ item.name }}</strong>
                    <div class="sub-condition">{{ item.is_used ? 'Вживаний' : 'Новий' }}</div>
                  </td>
                  <td>
                    <span class="cat-pill">
                      {{ categories.find(c => c.id === item.category_id)?.name || `ID: ${item.category_id}` }}
                    </span>
                  </td>
                  <td>
                    <div v-if="item.discount_price != null" class="price-discount-box">
                      <span class="old-price">{{ Number(item.price).toFixed(2) }} ₴</span>
                      <span class="active-discount">{{ Number(item.discount_price).toFixed(2) }} ₴</span>
                    </div>
                    <div v-else>
                      <strong>{{ Number(item.price).toFixed(2) }} ₴</strong>
                    </div>
                  </td>
                  <td>
                    <span :class="item.stock > 0 ? 'in-stock' : 'out-of-stock'">{{ item.stock }}</span>
                  </td>
                  <td class="actions-cell">
                    <button class="btn-action edit" @click="openEditModal(item)">Редагувати</button>
                    <button class="btn-action delete" @click="deleteProduct(item.id)">Видалити</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- ВКЛАДКА 2: Додати новий товар -->
        <div v-if="currentTab === 'add-product'" class="tab-content">
          <form @submit.prevent="submitProduct" class="product-form">
            <ProductFields v-model="form" :categories="categories" prefix="create" />
            <div class="images-section">
              <label>ФОТОГРАФІЇ ТОВАРУ</label>
              <div class="upload-controls">
                <input
                  ref="fileInputRef"
                  type="file"
                  multiple
                  accept=".jpg,.jpeg,.png,.webp,.gif"
                  @change="onFilesSelected"
                  class="file-input"
                />
                <span class="upload-hint">До 5 фото, до 5 МБ кожне: JPG, PNG, WebP, GIF. Можна обирати по черзі.</span>
              </div>

              <p v-if="uploadedImages.length" class="hint">
                Клікніть на фото, щоб зробити його <strong>ГОЛОВНИМ</strong> для каталогу:
              </p>

              <div class="previews-grid">
                <div
                  v-for="(img, index) in uploadedImages"
                  :key="index"
                  class="preview-card"
                  :class="{ 'is-main': mainImageIndex === index }"
                  @click="setMainImage(index)"
                >
                  <img :src="img.preview" alt="Прев'ю" />
                  <button type="button" class="btn-remove" @click.stop="removeImage(index)">✕</button>
                  <span class="main-badge" v-if="mainImageIndex === index">ГОЛОВНА</span>
                </div>
              </div>
            </div>

            <p v-if="statusMessage" class="status-msg success">{{ statusMessage }}</p>
            <p v-if="errorMessage" class="status-msg error">{{ errorMessage }}</p>

            <button type="submit" class="submit-btn" :disabled="isSubmitting">
              {{ isSubmitting ? 'ЗБЕРЕЖЕННЯ ДАНИХ...' : 'ОПУБЛІКУВАТИ ТОВАР' }}
            </button>
          </form>
        </div>

        <AdminOrders v-if="currentTab === 'orders'" />

        <!-- Модальне вікно швидкого редагування товару -->
      </div>
    </div>

    <div v-if="editingProduct" class="modal-overlay" @click.self="!galleryDirty && closeEditModal()">
      <div class="modal-box" role="dialog" aria-label="Редагування товару" @keydown.esc.prevent="closeEditModal">
        <h2>Редагування товару #{{ editingProduct.id }}</h2>
        <form id="product-edit-form" @submit.prevent="saveProductEdit" @input="fieldsSaved = false">
          <fieldset class="edit-fields" :disabled="savingEdit || galleryBusy">
            <ProductFields v-model="editingProduct" :categories="categories" prefix="edit" />
          </fieldset>
          <p v-if="editError" role="alert">{{ editError }}</p>
          <p v-if="fieldsSaved" role="status">Дані товару збережено.</p>
        </form>
        <ProductGalleryEditor :key="editingProduct.id" :product-id="editingProduct.id"
          :images="originalProduct.images" :disabled="savingEdit" @update="updateProductPhotos"
          @busy-change="galleryBusy = $event" @dirty-change="galleryDirty = $event" />
        <div class="modal-actions">
          <button type="button" class="btn-cancel" @click="closeEditModal" :disabled="savingEdit || galleryBusy">Скасувати</button>
          <button type="submit" form="product-edit-form" class="btn-save" :disabled="savingEdit || galleryBusy">Зберегти дані товару</button>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.admin-section-title { margin-bottom: 14px; font-size: 1.42rem; }

/* Таблиця списку товарів */
.admin-table {
  width: 100%;
  border-collapse: collapse;
  background: #ffffff;
  border: 1px solid var(--border);
}

.table-responsive {
  overflow-x: auto;
  border: 1px solid var(--workspace-line);
  border-radius: 8px !important;
}

.admin-table th, .admin-table td {
  padding: 12px 16px;
  border-bottom: 1px solid var(--border);
  text-align: left;
  font-size: 0.85rem;
}

.admin-table th {
  background-color: #f9fafb;
  font-weight: 900;
  letter-spacing: 0.04em;
  color: #374151;
}

.photo-cell {
  width: 70px;
}

.thumb-img {
  width: 50px;
  height: 50px;
  object-fit: cover;
  border: 1px solid var(--border);
}

.no-img-badge {
  font-size: 0.65rem;
  color: var(--text-muted);
  font-weight: 700;
}

.sub-condition {
  font-size: 0.75rem;
  color: var(--text-muted);
  margin-top: 2px;
}

.cat-pill {
  background: #f3f4f6;
  border: 1px solid #e5e7eb;
  padding: 4px 8px;
  font-size: 0.75rem;
  font-weight: 700;
}

.price-discount-box {
  display: flex;
  flex-direction: column;
}

.old-price {
  font-size: 0.75rem;
  text-decoration: line-through;
  color: #9ca3af;
}

.active-discount {
  color: #dc2626;
  font-weight: 900;
}

.actions-cell {
  white-space: nowrap;
}

.btn-action {
  min-height: 36px;
  padding: 6px 9px;
  margin: 2px;
  font-size: 0.8rem;
  font-weight: 650;
  cursor: pointer;
  border: 1px solid var(--workspace-control);
  border-radius: 5px !important;
  background: var(--workspace-surface);
}

.btn-action.edit {
  color: var(--workspace-ink);
}

.btn-action.delete {
  color: #992626;
  border-color: #ce9b9b;
}

/* Форма додавання */
.product-form {
  background: #ffffff;
  border: 1px solid var(--border);
  padding: clamp(14px, 3vw, 28px);
  border-radius: 8px !important;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.form-row {
  display: flex;
  gap: 16px;
}

.flex-2 {
  flex: 2;
}

.form-group {
  display: flex;
  flex-direction: column;
  flex: 1;
}

label {
  font-size: 0.75rem;
  font-weight: 800;
  letter-spacing: 0.05em;
  color: #111827;
  margin-bottom: 6px;
}

input, select, textarea {
  border: 1px solid #9ca3af;
  padding: 10px 12px;
  font-size: 0.9rem;
  font-family: inherit;
  color: #111827;
  background-color: #ffffff;
}

input:focus, select:focus, textarea:focus {
  border-color: var(--accent-orange);
}

.check-label {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  cursor: pointer;
  font-size: 0.85rem;
  font-weight: 600;
}

.images-section {
  border-top: 1px solid var(--border);
  padding-top: 18px;
}

.upload-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
  margin-bottom: 12px;
}

.file-input {
  max-width: 100%;
  border: 1px dashed #9ca3af;
  padding: 8px;
  background: #f9fafb;
}

.hint {
  font-size: 0.8rem;
  color: var(--text-muted);
  margin-bottom: 12px;
}

.previews-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.preview-card {
  width: 120px;
  height: 120px;
  border: 2px solid var(--border);
  position: relative;
  cursor: pointer;
  background-color: #f4f4f5;
}

.preview-card img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.preview-card.is-main {
  border: 3px solid var(--accent-orange);
}

.btn-remove {
  position: absolute;
  top: 3px;
  right: 3px;
  background: rgba(17, 24, 39, 0.85);
  color: #ffffff;
  border: none;
  width: 22px;
  height: 22px;
  font-size: 0.75rem;
  font-weight: 900;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

.btn-remove:hover {
  background: #dc2626;
}

.main-badge {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  background: var(--accent-orange);
  color: #ffffff;
  font-size: 0.65rem;
  font-weight: 900;
  text-align: center;
  padding: 3px 0;
}

.submit-btn {
  background: var(--workspace-accent);
  color: #ffffff;
  border: none;
  padding: 14px;
  font-weight: 900;
  font-size: 0.85rem;
  letter-spacing: 0.05em;
  cursor: pointer;
  margin-top: 10px;
}

.submit-btn:hover {
  background: #8f3816;
}

.submit-btn:disabled {
  background: #d1d5db;
  cursor: not-allowed;
}

.status-msg {
  font-weight: 700;
  font-size: 0.85rem;
  padding: 8px 12px;
}

.status-msg.success {
  background-color: #ecfdf5;
  color: #065f46;
  border: 1px solid #a7f3d0;
}

.status-msg.error {
  background-color: #fef2f2;
  color: #991b1b;
  border: 1px solid #fecaca;
}

.empty-state {
  background: #ffffff;
  border: 1px solid var(--border);
  padding: 40px;
  text-align: center;
  color: var(--text-muted);
  font-weight: 600;
}

/* Модальне вікно */
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.6);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.modal-box {
  background: #ffffff;
  padding: clamp(14px, 4vw, 30px);
  width: calc(100% - 24px);
  max-width: 550px;
  max-height: calc(100dvh - 24px);
  overflow: auto;
  border: 2px solid var(--border-dark);
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.modal-box h2 {
  font-size: 1.2rem;
  font-weight: 900;
}

.edit-fields { border: 0; margin: 0; padding: 0; min-width: 0; }

.modal-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 10px;
}

.btn-cancel {
  background: #e5e7eb;
  border: none;
  padding: 10px 18px;
  font-weight: 800;
  cursor: pointer;
}

.btn-save {
  background: var(--accent-orange);
  color: #ffffff;
  border: none;
  padding: 10px 18px;
  font-weight: 800;
  cursor: pointer;
}

</style>
