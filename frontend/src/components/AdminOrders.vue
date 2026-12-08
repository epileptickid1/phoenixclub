<script setup>
import { reactive, ref, watch } from 'vue';
import api from '../api';
import { accountError } from '../account';
import { useAdminRecordDetails } from '../useAdminRecordDetails';
import AdminRecord from './AdminRecord.vue';
import AdminStatusSelect from './AdminStatusSelect.vue';
import OrderDetails from './OrderDetails.vue';
import OrderStatusChart from './OrderStatusChart.vue';
import Pagination from './Pagination.vue';
import StoreChat from './StoreChat.vue';

const statuses = {
  'новий': 'Новий', 'підтверджено': 'Підтверджено', 'відправлено': 'Відправлено',
  'виконано': 'Виконано', 'скасовано': 'Скасовано',
};
const transitions = {
  'новий': ['підтверджено', 'скасовано'], 'підтверджено': ['відправлено', 'скасовано'],
  'відправлено': ['виконано'],
};
const payments = { unpaid: 'Не оплачено', paid: 'Оплачено', failed: 'Помилка оплати', refunded: 'Повернено', unknown: 'Невідомо' };

const pageSize = 20;
const emptySearch = { orderId: '', date: '', phone: '', email: '' };
const searchFields = reactive({ ...emptySearch });
const appliedSearch = ref(null);
const page = ref(1);
const statusFilter = ref('');
const total = ref(0);
const orders = ref([]);
const loading = ref(true);
const listError = ref('');
const reload = ref(0);
const chartRevision = ref(0);
const changingId = ref(null);
const changeError = ref(null);
const { expandedId, detail, detailError, loadingDetail, refreshDetail } = useAdminRecordDetails('/admin/orders');

watch([page, statusFilter, appliedSearch, reload], async ([requestedPage, status, filters], _, onCleanup) => {
  const controller = new AbortController();
  const { signal } = controller;
  onCleanup(() => controller.abort());
  loading.value = true;
  listError.value = '';
  try {
    const params = { page: requestedPage, page_size: pageSize, status: status || undefined };
    const { data, headers } = filters
      ? await api.post('/admin/orders/search', { ...params, ...filters }, { signal })
      : await api.get('/admin/orders', { params, signal });
    if (signal.aborted) return;
    total.value = Number(headers['x-total-count']);
    const lastPage = Math.max(1, Math.ceil(total.value / pageSize));
    if (requestedPage > lastPage) {
      changePage(lastPage);
      return;
    }
    orders.value = data;
  } catch (error) {
    if (!signal.aborted) listError.value = accountError(error);
  } finally {
    if (!signal.aborted) loading.value = false;
  }
}, { immediate: true });

function changePage(nextPage) {
  expandedId.value = null;
  changeError.value = null;
  page.value = nextPage;
}

function applySearch() {
  const { orderId, date, phone, email } = searchFields;
  const filters = {};
  if (orderId) filters.order_id = orderId;
  if (phone) filters.phone = phone;
  if (email) filters.email = email;
  if (date) {
    // Match the local calendar date displayed on each order, including clock changes.
    const nextDate = new Date(`${date}T00:00:00Z`);
    nextDate.setUTCDate(nextDate.getUTCDate() + 1);
    filters.created_from = new Date(`${date}T00:00:00`).toISOString();
    filters.created_before = new Date(nextDate.toISOString().slice(0, -1)).toISOString();
  }
  appliedSearch.value = Object.keys(filters).length ? filters : null;
  changePage(1);
}

function resetSearch() {
  Object.assign(searchFields, emptySearch);
  statusFilter.value = '';
  applySearch();
}

async function changeStatus(order, status) {
  if (changingId.value !== null) return;
  changingId.value = order.id;
  changeError.value = null;
  try {
    const { data } = await api.put(`/admin/orders/${order.id}/status`, { status });
    order.status = data.new_status;
    if (statusFilter.value && order.status !== statusFilter.value) {
      if (expandedId.value === order.id) expandedId.value = null;
      reload.value++;
    }
  } catch (error) {
    changeError.value = { id: order.id, message: accountError(error) };
    reload.value++;
  } finally {
    if (expandedId.value === order.id) refreshDetail();
    chartRevision.value++;
    changingId.value = null;
  }
}
</script>

<template>
  <section aria-label="Список замовлень" class="admin-records">
    <h2 class="orders-heading">Замовлення</h2>
    <form class="orders-controls" aria-label="Пошук замовлень" autocomplete="off" @submit.prevent="applySearch">
      <label>Статус замовлення
        <select v-model="statusFilter" :disabled="changingId !== null" @change="changePage(1)">
          <option value="">Усі статуси</option>
          <option v-for="(label, status) in statuses" :key="status" :value="status">{{ label }}</option>
        </select>
      </label>
      <label>Номер замовлення
        <input v-model="searchFields.orderId" type="number" min="1" max="2147483647" />
      </label>
      <label>Дата замовлення
        <input v-model="searchFields.date" type="date" max="9999-12-31" />
      </label>
      <label>Телефон клієнта
        <input v-model.trim="searchFields.phone" type="tel" maxlength="40" />
      </label>
      <label>Email клієнта
        <input v-model.trim="searchFields.email" type="search" inputmode="email" maxlength="320" />
      </label>
      <div class="orders-actions">
        <button type="submit" class="workspace-secondary" :disabled="changingId !== null">Знайти</button>
        <button type="button" class="workspace-secondary" :disabled="changingId !== null" @click="resetSearch">Скинути</button>
      </div>
    </form>
    <p v-if="listError" role="alert" class="account-error">{{ listError }}</p>
    <button v-if="listError" type="button" class="workspace-secondary" @click="reload++">Спробувати ще раз</button>
    <p v-if="loading && !orders.length" role="status">Завантажуємо замовлення…</p>
    <p v-else-if="!orders.length && !listError" class="empty-account" role="status">
      {{ statusFilter || appliedSearch ? 'Замовлень за цими фільтрами немає.' : 'Замовлень поки немає.' }}
    </p>
    <ul v-if="orders.length" class="admin-record-list" role="list">
      <AdminRecord v-for="order in orders" :key="order.id"
        :title="`#${order.id} · Деталі`" :date="order.created_at"
        :customer="order.customer_name" amount-label="Сума"
        :expanded="expandedId === order.id"
        @toggle="expandedId = expandedId === order.id ? null : order.id">
        <template #contact>
          <small v-if="order.customer_phone">{{ order.customer_phone }}</small>
          <small v-if="order.customer_email">{{ order.customer_email }}</small>
        </template>
        <template #amount>
          <strong>{{ Number(order.total_amount).toFixed(2) }} ₴</strong>
          <small>{{ payments[order.payment_status] || order.payment_status }}</small>
        </template>
        <template #status>
          <AdminStatusSelect :status="order.status" :label="`Статус замовлення #${order.id}`"
            :disabled="loading || changingId !== null || !transitions[order.status]?.length"
            @change="changeStatus(order, $event)">
            <option v-if="!statuses[order.status]" :value="order.status">{{ order.status }}</option>
            <option v-for="(label, status) in statuses" :key="status" :value="status"
              :disabled="status !== order.status && !transitions[order.status]?.includes(status)">{{ label }}</option>
          </AdminStatusSelect>
          <small v-if="changingId === order.id" role="status">Зберігаємо…</small>
        </template>
        <p v-if="detailError" class="account-error" role="alert">{{ detailError }}</p>
        <button v-if="detailError" type="button" class="workspace-secondary" @click="refreshDetail">Повторити завантаження</button>
        <p v-if="loadingDetail && detail?.id !== order.id" role="status">Завантажуємо деталі…</p>
        <template v-if="detail?.id === order.id">
          <OrderDetails :order="detail" />
          <StoreChat v-if="detail.account_id" :key="detail.account_id" :account-id="detail.account_id" />
        </template>
        <template #feedback>
          <p v-if="changeError?.id === order.id" role="alert" class="admin-record-feedback account-error">{{ changeError.message }}</p>
        </template>
      </AdminRecord>
    </ul>
    <Pagination :page="page" :total="total" :page-size="pageSize" :busy="loading || changingId !== null" @change="changePage" />
    <OrderStatusChart :status-revision="chartRevision" />
  </section>
</template>

<style scoped>
.orders-heading { margin: 0 0 12px; font-size: 1.18rem; line-height: 1.35; }
.orders-controls { display: flex; flex-wrap: wrap; align-items: end; gap: 12px; margin-bottom: 16px; }
.orders-controls label { display: grid; flex: 1 1 9rem; min-width: 0; gap: 5px; font-size: .86rem; }
.orders-controls :is(input, select) {
  width: 100%;
  min-width: 0;
  min-height: 42px;
  padding: 6px 8px;
  border: 1px solid var(--workspace-control, #8593a4);
  border-radius: 7px;
  color: inherit;
  background: var(--workspace-surface, white);
  font: inherit;
}
.orders-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.admin-record-list { display: grid; gap: 10px; margin: 0 0 24px; padding: 0; }
</style>
