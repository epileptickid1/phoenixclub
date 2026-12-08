<script setup>
import { onMounted, ref } from 'vue';
import { accountError, customerApi } from '../account';
import AccountRecord from './AccountRecord.vue';
import OrderDetails from './OrderDetails.vue';

const pageSize = 50;
const orders = ref([]);
const expandedId = ref(null);
const selected = ref(null);
const listError = ref('');
const detailError = ref('');
const offset = ref(0);
const busy = ref(false);
const loading = ref(true);
const loadingDetail = ref(false);
let detailRequest = 0;

function closeDetail() {
  detailRequest++;
  expandedId.value = null;
  selected.value = null;
  detailError.value = '';
  loadingDetail.value = false;
}

async function load(nextOffset = 0) {
  closeDetail();
  loading.value = true;
  listError.value = '';
  try {
    orders.value = (await customerApi.get('/account/orders', { params: { offset: nextOffset } })).data;
    offset.value = nextOffset;
  } catch (error) {
    listError.value = accountError(error);
  } finally {
    loading.value = false;
  }
}

async function select(id) {
  const request = ++detailRequest;
  loadingDetail.value = true;
  detailError.value = '';
  try {
    const { data } = await customerApi.get(`/account/orders/${id}`);
    if (request === detailRequest) {
      selected.value = data;
      orders.value = orders.value.map(order => order.id === id ? data : order);
    }
  } catch (error) {
    if (request === detailRequest) detailError.value = accountError(error);
  } finally {
    if (request === detailRequest) loadingDetail.value = false;
  }
}

function toggle(id) {
  const wasExpanded = expandedId.value === id;
  closeDetail();
  if (wasExpanded) return;
  expandedId.value = id;
  select(id);
}

async function cancel() {
  if (busy.value || !selected.value || !confirm('Скасувати це замовлення?')) return;
  const { id } = selected.value;
  busy.value = true;
  detailError.value = '';
  try {
    const { data } = await customerApi.post(`/account/orders/${id}/cancel`);
    selected.value = { ...selected.value, status: data.new_status };
    orders.value = orders.value.map(order => order.id === id ? selected.value : order);
    await select(id);
  } catch (error) {
    if (error.response?.status === 409) await select(id);
    detailError.value = accountError(error);
  } finally {
    busy.value = false;
  }
}

onMounted(() => load());
</script>

<template>
  <p v-if="listError" role="alert" class="account-error">{{ listError }}</p>
  <p v-if="loading" role="status">Завантажуємо замовлення…</p>
  <p v-else-if="!orders.length && !listError" class="workspace-empty">
    У вашому обліковому записі ще немає замовлень.
    <router-link to="/category/all">Перейти до каталогу</router-link>
  </p>
  <ul v-if="!loading && orders.length" class="record-list">
    <AccountRecord
      v-for="order in orders"
      :key="order.id"
      :expanded="expandedId === order.id"
      :disabled="busy"
      @toggle="toggle(order.id)"
    >
      <template #summary>
        <strong>#{{ order.id }} · {{ order.status }}</strong>
        <small>{{ new Date(order.created_at).toLocaleDateString('uk-UA') }}</small>
      </template>
      <template #value><strong>{{ Number(order.total_amount).toFixed(2) }} ₴</strong></template>
      <p v-if="detailError" role="alert" class="account-error">{{ detailError }}</p>
      <p v-if="loadingDetail && !selected" role="status">Завантажуємо замовлення…</p>
      <template v-if="selected">
        <OrderDetails :order="selected" />
        <button
          v-if="['новий', 'підтверджено'].includes(selected.status)"
          type="button"
          :disabled="busy"
          @click="cancel"
        >Скасувати замовлення до відправлення</button>
      </template>
    </AccountRecord>
  </ul>
  <nav v-if="offset || orders.length === pageSize" class="account-tabs" aria-label="Сторінки замовлень">
    <button v-if="offset" type="button" :disabled="loading || busy" @click="load(offset - pageSize)">Новіші</button>
    <button v-if="orders.length === pageSize" type="button" :disabled="loading || busy" @click="load(offset + pageSize)">Старіші</button>
  </nav>
</template>
