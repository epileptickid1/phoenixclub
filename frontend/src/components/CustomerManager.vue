<script setup>
import { onMounted, ref } from 'vue';
import api from '../api';
import { accountError } from '../account';
import StoreChat from './StoreChat.vue';
const customers = ref([]), selected = ref(null), query = ref(''), offset = ref(0), reason = ref(''), error = ref(''), busy = ref(false), loading = ref(false);
let listRequest = 0, detailRequest = 0;
async function load() {
  const request = ++listRequest;
  loading.value = true; error.value = '';
  try { const { data } = await api.get('/admin/customers', { params: { q: query.value, offset: offset.value } }); if (request === listRequest) customers.value = data; }
  catch (e) { if (request === listRequest) error.value = accountError(e); } finally { if (request === listRequest) loading.value = false; }
}
async function select(id) {
  const request = ++detailRequest;
  selected.value = null; reason.value = ''; error.value = '';
  try { const { data } = await api.get(`/admin/customers/${id}`); if (request === detailRequest) selected.value = data; }
  catch (e) { if (request === detailRequest) error.value = accountError(e); }
}
async function changeAccess() {
  if (busy.value || !reason.value.trim()) return;
  if (!confirm(selected.value.is_active ? 'Заблокувати вхід клієнта та завершити його сеанси?' : 'Відновити доступ клієнта?')) return;
  busy.value = true; error.value = '';
  const id = selected.value.id;
  try {
    await api.patch(`/admin/customers/${id}/access`, { active: !selected.value.is_active, expected_active: selected.value.is_active, reason: reason.value });
    await select(id); await load();
  } catch (e) { error.value = accountError(e); } finally { busy.value = false; }
}
onMounted(load);
</script>
<template>
  <section class="account-page customer-manager">
    <h2>Клієнти</h2>
    <form class="account-form" @submit.prevent="offset = 0; load()"><label>Пошук клієнта<input v-model="query" maxlength="200" placeholder="Пошта, ім’я або телефон" /></label><button :disabled="loading">Знайти клієнта</button></form>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <p v-if="loading" role="status">Завантаження…</p>
    <div v-else class="record-list"><button v-for="customer in customers" :key="customer.id" :disabled="busy" :aria-pressed="selected?.id === customer.id" @click="select(customer.id)"><span><strong>{{ [customer.first_name, customer.last_name].filter(Boolean).join(' ') || 'Покупець' }}</strong><small>{{ customer.email }}</small></span><span>{{ customer.is_active ? 'Активний' : 'Заблокований' }}</span></button></div>
    <p v-if="!loading && !customers.length">Клієнтів не знайдено.</p>
    <div class="account-tabs"><button v-if="offset" :disabled="loading" @click="offset -= 50; load()">Попередні</button><button v-if="customers.length === 50" :disabled="loading" @click="offset += 50; load()">Наступні</button></div>
    <section v-if="selected" class="record-detail">
      <h2>{{ selected.email }}</h2><p>{{ [selected.first_name, selected.last_name].filter(Boolean).join(' ') || 'Ім’я не вказано' }} · {{ selected.phone || 'Телефон не вказано' }}</p>
      <p>Доступ: {{ selected.is_active ? 'Активний' : 'Заблокований' }}. Пошта {{ selected.is_verified ? 'підтверджена' : 'не підтверджена' }}.</p>
      <form class="account-form" @submit.prevent="changeAccess"><label>Причина зміни доступу<textarea v-model="reason" maxlength="2000" required /></label><p>Блокування забороняє вхід і доступ до кабінету та завершує сеанси. Історія покупок, заявок і повідомлень зберігається.</p><button :disabled="busy || !reason.trim()">{{ selected.is_active ? 'Заблокувати клієнта' : 'Розблокувати клієнта' }}</button></form>
      <h3>Історія доступу</h3><p v-if="!selected.history.length">Змін ще не було.</p><ol><li v-for="event in selected.history" :key="event.id">{{ new Date(event.created_at).toLocaleString('uk-UA') }} · {{ event.actor }} · {{ event.active ? 'Доступ відновлено' : 'Заблоковано' }} — {{ event.reason }}</li></ol>
      <h3>Чат із клієнтом</h3><StoreChat :key="selected.id" :account-id="selected.id" />
    </section>
  </section>
</template>
<style scoped>.customer-manager { max-width: none; margin: 0; } h2, small, li { overflow-wrap: anywhere; } li { margin: 12px 0; }</style>
