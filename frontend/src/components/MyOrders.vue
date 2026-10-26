<script setup>
import { onMounted, ref } from 'vue';
import { accountError, customerApi } from '../account';
import OrderDetails from './OrderDetails.vue';
const orders = ref([]); const selected = ref(null); const error = ref(''); const offset = ref(0); const busy = ref(false);
async function load() { try { orders.value = (await customerApi.get('/account/orders', { params: { offset: offset.value } })).data; } catch (err) { error.value = accountError(err); } }
async function select(id) { try { selected.value = (await customerApi.get(`/account/orders/${id}`)).data; } catch (err) { error.value = accountError(err); } }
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
  <p v-if="!orders.length">У вашому обліковому записі ще немає замовлень.</p>
  <div class="account-tabs"><button v-for="order in orders" :key="order.id" @click="select(order.id)">#{{ order.id }} · {{ order.status }} · {{ Number(order.total_amount).toFixed(2) }} ₴</button></div>
  <div class="account-tabs"><button v-if="offset" @click="offset -= 50; load()">Новіші</button><button v-if="orders.length === 50" @click="offset += 50; load()">Старіші</button></div>
  <OrderDetails v-if="selected" :order="selected" />
  <button v-if="selected && ['новий','підтверджено'].includes(selected.status)" :disabled="busy" @click="cancel">Скасувати замовлення до відправлення</button>
</template>
