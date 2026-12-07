<script setup>
import { computed, ref, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import api from '../api';
import Pagination from '../components/Pagination.vue';
import ProductFields from '../components/ProductFields.vue';
import ProductGalleryEditor from '../components/ProductGalleryEditor.vue';
import BulkPrices from '../components/BulkPrices.vue';
import { productChanges } from '../productFields';
import OrderDetails from '../components/OrderDetails.vue';
import OrderStatusChart from '../components/OrderStatusChart.vue';
import StoreChat from '../components/StoreChat.vue';
import PlatformManager from '../components/PlatformManager.vue';
import CustomerManager from '../components/CustomerManager.vue';
import AdminSupportView from './AdminSupportView.vue';
import { clearAdminSession } from '../adminSession';

const router = useRouter();
const route = useRoute();
const tabs = ['manage-products', 'add-product', 'orders', 'repairs', 'chat', 'platforms', 'customers'];
const currentTab = computed({
  get: () => tabs.includes(route.query.tab) ? route.query.tab : 'manage-products',
  set: tab => router.push({ path: '/admin', query: { tab } }),
});
const fileInputRef = ref(null);

const categories = ref([]);
const savingEdit = ref(false);
const productsList = ref([]);
const loadingProducts = ref(false);
const productPage = ref(1);
const productTotal = ref(0);
const priceSelection = ref([]);
function pricesApplied(count) {
  priceSelection.value = [];
  statusMessage.value = 'Ціни оновлено. Товарів: ' + count;
  loadProducts();
}
const orderPage = ref(1);
const orderTotal = ref(0);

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

const loadCategories = async () => {
  try {
    const res = await api.get('/categories');
    categories.value = res.data;
    if (categories.value.length > 0 && !form.value.category_id) {
      form.value.category_id = categories.value[0].id;
    }
  } catch (err) {
    console.error('Помилка завантаження категорій:', err);
  }
};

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

const ordersList = ref([]);
const loadingOrders = ref(false);
const orderDetails = ref(null);
const orderStatusRevision = ref(0);
async function showOrder(id) {
  try { orderDetails.value = (await api.get(`/admin/orders/${id}`)).data; }
  catch (err) { errorMessage.value = err.response?.data?.detail || 'Не вдалося завантажити замовлення'; }
}

const loadOrders = async () => {
  try {
    loadingOrders.value = true;
    const res = await api.get('/admin/orders', { params: { page: orderPage.value } });
    ordersList.value = res.data;
    orderTotal.value = Number(res.headers['x-total-count']);
  } catch (err) {
    errorMessage.value = 'Помилка завантаження замовлень: ' + (err.response?.data?.detail || err.message);
  } finally {
    loadingOrders.value = false;
  }
};

const changeOrderStatus = async (orderId, newStatus) => {
  try {
    await api.put(`/admin/orders/${orderId}/status`, { status: newStatus });
    const order = ordersList.value.find(o => o.id === orderId);
    if (order) order.status = newStatus;
    if (orderDetails.value?.id === orderId) await showOrder(orderId);
  } catch (err) {
    errorMessage.value = err.response?.data?.detail || 'Не вдалося оновити статус замовлення';
    await loadOrders();
  } finally {
    orderStatusRevision.value++;
  }
};

const changeProductPage = (value) => { productPage.value = value; loadProducts(); };
const changeOrderPage = (value) => { orderPage.value = value; loadOrders(); };
const transitions = {
  'новий': ['підтверджено', 'скасовано'], pending: ['підтверджено', 'скасовано'],
  'підтверджено': ['відправлено', 'скасовано'], 'відправлено': ['виконано'],
  'виконано': [], 'скасовано': [],
};
onMounted(() => {
  loadCategories();
  loadProducts();
  loadOrders();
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
  <div class="admin-panel">
    <div class="admin-header">
      <div>
        <h1>ПАНЕЛЬ АДМІНІСТРАТОРА</h1>
        <p>Управління каталогом та товарами PhoenixClub</p>
      </div>
      <button @click="handleLogout" class="btn-logout">ВИХІД</button>
    </div>

    <p v-if="errorMessage" role="alert" class="error-message">{{ errorMessage }}</p>
    <!-- Вкладки панелі -->
    <div class="admin-tabs">
      <button 
        :class="{ active: currentTab === 'manage-products' }" 
        @click="currentTab = 'manage-products'"
      >
        КЕРУВАННЯ ТОВАРАМИ
      </button>
      <button 
        :class="{ active: currentTab === 'add-product' }" 
        @click="currentTab = 'add-product'"
      >
        ДОДАТИ ТОВАР
      </button>
      <button 
        :class="{ active: currentTab === 'orders' }" 
        @click="currentTab = 'orders'"
      >
        ЗАМОВЛЕННЯ
      </button>
      <button :class="{ active: currentTab === 'repairs' }" :aria-pressed="currentTab === 'repairs'" @click="currentTab = 'repairs'">РЕМОНТ</button>
      <button :class="{ active: currentTab === 'chat' }" :aria-pressed="currentTab === 'chat'" @click="currentTab = 'chat'">ЧАТ ІЗ КЛІЄНТАМИ</button>
      <button :class="{ active: currentTab === 'platforms' }" :aria-pressed="currentTab === 'platforms'" @click="currentTab = 'platforms'">ПЛАТФОРМИ</button>
      <button :class="{ active: currentTab === 'customers' }" :aria-pressed="currentTab === 'customers'" @click="currentTab = 'customers'">КЛІЄНТИ</button>
    </div>
    <AdminSupportView v-if="['repairs', 'chat'].includes(currentTab)" :key="currentTab" :mode="currentTab" embedded />
    <PlatformManager v-if="currentTab === 'platforms'" />
    <CustomerManager v-if="currentTab === 'customers'" />

    <!-- ВКЛАДКА 1: Керування товарами -->
    <div v-if="currentTab === 'manage-products'" class="tab-content">
      <BulkPrices v-if="priceSelection.length" :ids="priceSelection" @applied="pricesApplied" @clear="priceSelection = []" />
      <Pagination :page="productPage" :total="productTotal" :busy="loadingProducts" @change="changeProductPage" />
      <div v-if="loadingProducts" class="empty-state">ЗАВАНТАЖЕННЯ СПИСКУ ТОВАРІВ...</div>
      <div v-else-if="productsList.length === 0" class="empty-state">У каталозі поки немає жодного товару.</div>
      
      <div v-else class="table-responsive">
        <table class="admin-table">
          <thead>
            <tr>
              <th scope="col">Для зміни цін</th><th>ФОТО</th>
              <th>НАЗВА</th>
              <th>КАТЕГОРІЯ</th>
              <th>ЦІНА / ЗНИЖКА</th>
              <th>СТАТУС НАЯВНОСТІ</th>
              <th>ДІЇ</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in productsList" :key="item.id">
              <td><input type="checkbox" v-model="priceSelection" :value="item.id"
                :disabled="priceSelection.length >= 100 && !priceSelection.includes(item.id)"
                :aria-label="'Обрати для зміни цін: ' + item.name"></td>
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
                <button class="btn-action edit" @click="openEditModal(item)">РЕДАГУВАТИ</button>
                <button class="btn-action delete" @click="deleteProduct(item.id)">ВИДАЛИТИ</button>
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

    <!-- ВКЛАДКА 3: Замовлення -->
    <div v-if="currentTab === 'orders'" class="tab-content">
      <OrderStatusChart :status-revision="orderStatusRevision" />
      <Pagination :page="orderPage" :total="orderTotal" :busy="loadingOrders" @change="changeOrderPage" />
      <div v-if="loadingOrders" class="empty-state">ЗАВАНТАЖЕННЯ СПИСКУ ЗАМОВЛЕНЬ...</div>
      <div v-else-if="ordersList.length === 0" class="empty-state">Список замовлень наразі порожній.</div>

      <div v-else class="table-responsive">
        <table class="admin-table">
          <thead>
            <tr>
              <th>№</th>
              <th>ДАТА</th>
              <th>КЛІЄНТ</th>
              <th>ТЕЛЕФОН / EMAIL</th>
              <th>СКЛАД ЗАМОВЛЕННЯ</th>
              <th>СУМА</th>
              <th>СТАТУС</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="order in ordersList" :key="order.id">
              <td><button @click="showOrder(order.id)">#{{ order.id }} · Деталі</button></td>
              <td>{{ new Date(order.created_at).toLocaleDateString('uk-UA') }}</td>
              <td><strong>{{ order.customer_name }}</strong></td>
              <td>
                <div>{{ order.customer_phone }}</div>
                <small v-if="order.customer_email" class="sub-condition">{{ order.customer_email }}</small>
              </td>
              <td>
                <ul class="order-items-bullet">
                  <li v-for="(it, idx) in order.items" :key="idx">
                    {{ it.product_name }} × {{ it.quantity }} ({{ it.price }} ₴)
                  </li>
                </ul>
              </td>
              <td><strong>{{ Number(order.total_amount).toFixed(2) }} ₴</strong></td>
              <td>
                <select
                  class="status-select"
                  :value="order.status"
                  @change="changeOrderStatus(order.id, $event.target.value)"
                >
                  <option value="новий" :disabled="order.status !== 'новий' && !(transitions[order.status] || []).includes('новий')">Новий</option>
                  <option value="підтверджено" :disabled="order.status !== 'підтверджено' && !(transitions[order.status] || []).includes('підтверджено')">Підтверджено</option>
                  <option value="відправлено" :disabled="order.status !== 'відправлено' && !(transitions[order.status] || []).includes('відправлено')">Відправлено</option>
                  <option value="виконано" :disabled="order.status !== 'виконано' && !(transitions[order.status] || []).includes('виконано')">Виконано</option>
                  <option value="скасовано" :disabled="order.status !== 'скасовано' && !(transitions[order.status] || []).includes('скасовано')">Скасовано</option>
                </select>
                <p>Оплата: {{ order.payment_status === 'unpaid' ? 'Не оплачено' : order.payment_status === 'unknown' ? 'Невідомо' : order.payment_status }}</p>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <section v-if="orderDetails && currentTab === 'orders'" class="account-page">
      <button @click="orderDetails = null">Закрити деталі</button>
      <OrderDetails :order="orderDetails" />
      <StoreChat v-if="orderDetails.account_id" :key="orderDetails.account_id" :account-id="orderDetails.account_id" />
    </section>

    <!-- Модальне вікно швидкого редагування товару -->
    <div v-if="editingProduct" class="modal-overlay" @click.self="!galleryDirty && closeEditModal()">
      <div class="modal-box" role="dialog" aria-label="Редагування товару" @keydown.esc.prevent="closeEditModal">
        <h2>РЕДАГУВАННЯ ТОВАРУ #{{ editingProduct.id }}</h2>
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
          <button type="button" class="btn-cancel" @click="closeEditModal" :disabled="savingEdit || galleryBusy">СКАСУВАТИ</button>
          <button type="submit" form="product-edit-form" class="btn-save" :disabled="savingEdit || galleryBusy">ЗБЕРЕГТИ ДАНІ ТОВАРУ</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.admin-panel {
  max-width: 1100px;
  margin: 0 auto;
}

.admin-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 2px solid var(--border-dark);
  padding-bottom: 16px;
  margin-bottom: 24px;
}

.admin-header h1 {
  font-size: 1.6rem;
  font-weight: 900;
  letter-spacing: -0.02em;
  color: #111827;
}

.admin-header p {
  color: var(--text-muted);
  font-size: 0.85rem;
  font-weight: 600;
  margin-top: 4px;
}

.btn-logout {
  background: transparent;
  border: 2px solid var(--border-dark);
  color: #111827;
  padding: 8px 16px;
  font-weight: 800;
  font-size: 0.75rem;
  letter-spacing: 0.05em;
  cursor: pointer;
}

.btn-logout:hover {
  background: var(--border-dark);
  color: #ffffff;
}

.admin-tabs {
  flex-wrap: wrap;
  display: flex;
  gap: 8px;
  margin-bottom: 24px;
}

.admin-tabs button {
  background: var(--bg-secondary);
  border: 1px solid var(--border);
  color: #374151;
  padding: 12px 24px;
  font-weight: 800;
  font-size: 0.8rem;
  letter-spacing: 0.05em;
  cursor: pointer;
}

.admin-tabs button.active {
  background: var(--border-dark);
  color: #ffffff;
  border-color: var(--border-dark);
}

/* Таблиця списку товарів */
.admin-table {
  width: 100%;
  border-collapse: collapse;
  background: #ffffff;
  border: 1px solid var(--border);
}

.table-responsive { overflow-x: auto; }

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

.stock-toggle-btn {
  padding: 6px 10px;
  font-size: 0.7rem;
  font-weight: 900;
  border: none;
  cursor: pointer;
}

.stock-toggle-btn.in-stock {
  background-color: #ecfdf5;
  color: #065f46;
  border: 1px solid #a7f3d0;
}

.stock-toggle-btn.out-of-stock {
  background-color: #fef2f2;
  color: #991b1b;
  border: 1px solid #fecaca;
}

.actions-cell {
  display: flex;
  gap: 6px;
}

.btn-action {
  padding: 6px 10px;
  font-size: 0.7rem;
  font-weight: 800;
  cursor: pointer;
  border: none;
}

.btn-action.edit {
  background: #111827;
  color: #fff;
}

.btn-action.delete {
  background: #dc2626;
  color: #fff;
}

/* Форма додавання */
.product-form {
  background: #ffffff;
  border: 1px solid var(--border);
  padding: 28px;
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
  gap: 16px;
  margin-bottom: 12px;
}

.file-input {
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
  background: var(--accent-orange);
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
  background: var(--accent-orange-hover);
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

.order-items-bullet {
  list-style: none;
  padding: 0;
  margin: 0;
  font-size: 0.8rem;
}

.order-items-bullet li {
  padding: 2px 0;
}

.status-select {
  padding: 4px 8px;
  font-size: 0.75rem;
  font-weight: 700;
  border: 1px solid var(--border);
  background: #f9fafb;
}
</style>
