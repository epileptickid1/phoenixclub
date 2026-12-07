<script setup>
import { onMounted, ref } from 'vue';
import { accountError, customerApi } from '../account';
import OrderDetails from './OrderDetails.vue';
const orders = ref([]); const selected = ref(null); const error = ref(''); const offset = ref(0); const busy = ref(false);
const loading = ref(true);
let detailRequest = 0;
async function load() {
  loading.value = true; error.value = '';
  try { orders.value = (await customerApi.get('/account/orders', { params: { offset: offset.value } })).data; }
  catch (err) { error.value = accountError(err); } finally { loading.value = false; }
}
async function select(id) {
  const request = ++detailRequest;
  selected.value = null; error.value = '';
  try { const { data } = await customerApi.get(`/account/orders/${id}`); if (request === detailRequest) selected.value = data; }
  catch (err) { if (request === detailRequest) error.value = accountError(err); }
}
async function cancel() {
  if (busy.value || !confirm('Скасувати це замовлення?')) return;
  busy.value = true; error.value = '';
  try { await customerApi.post(`/account/orders/${selected.value.id}/cancel`); await select(selected.value.id); await load(); }
  catch (err) { error.value = accountError(err); } finally { busy.value = false; }
}
onMounted(load);
</script>
<template>
  <p v-if="error" role="alert" class="account-error">{{ error }}</p>
  <p v-if="loading" role="status">Завантажуємо замовлення…</p>
  <p v-else-if="!orders.length && !error">У вашому обліковому записі ще немає замовлень.</p>
  <div class="record-list"><button v-for="order in orders" :key="order.id" :disabled="busy" :aria-pressed="selected?.id === order.id" @click="select(order.id)"><span><strong>#{{ order.id }} · {{ order.status }}</strong><small>{{ new Date(order.created_at).toLocaleDateString('uk-UA') }}</small></span><strong>{{ Number(order.total_amount).toFixed(2) }} ₴</strong></button></div>
  <div class="account-tabs"><button v-if="offset" :disabled="loading || busy" @click="offset -= 50; load()">Новіші</button><button v-if="orders.length === 50" :disabled="loading || busy" @click="offset += 50; load()">Старіші</button></div>
  <section v-if="selected" class="record-detail"><button :disabled="busy" @click="selected = null">Закрити деталі</button><OrderDetails :order="selected" /></section>
  <button v-if="selected && ['новий','підтверджено'].includes(selected.status)" :disabled="busy" @click="cancel">Скасувати замовлення до відправлення</button>
</template>
