<script setup>
import { onMounted, ref } from 'vue';
import api from '../api';
import { accountError } from '../account';
import AccountRecord from './AccountRecord.vue';
import StoreChat from './StoreChat.vue';

const pageSize = 50;
const customers = ref([]);
const selectedId = ref(null);
const selected = ref(null);
const query = ref('');
const submittedQuery = ref('');
const offset = ref(0);
const reason = ref('');
const listError = ref('');
const detailError = ref('');
const busy = ref(false);
const loading = ref(true);
const loadingDetail = ref(false);
let listRequest = 0;
let detailRequest = 0;

function closeDetail() {
  detailRequest++;
  selectedId.value = null;
  selected.value = null;
  reason.value = '';
  detailError.value = '';
  loadingDetail.value = false;
}

async function load(nextOffset = 0) {
  closeDetail();
  const request = ++listRequest;
  loading.value = true;
  listError.value = '';
  try {
    const { data } = await api.get('/admin/customers', { params: { q: submittedQuery.value, offset: nextOffset } });
    if (request === listRequest) {
      customers.value = data;
      offset.value = nextOffset;
    }
  } catch (error) {
    if (request === listRequest) listError.value = accountError(error);
  } finally {
    if (request === listRequest) loading.value = false;
  }
}

function search() {
  if (busy.value) return;
  submittedQuery.value = query.value.trim();
  load();
}

async function loadDetail(id) {
  const request = ++detailRequest;
  loadingDetail.value = true;
  detailError.value = '';
  try {
    const { data } = await api.get(`/admin/customers/${id}`);
    if (request === detailRequest) {
      selected.value = data;
      customers.value = customers.value.map(customer => customer.id === id
        ? { ...customer, is_active: data.is_active, is_verified: data.is_verified }
        : customer);
    }
  } catch (error) {
    if (request === detailRequest) detailError.value = accountError(error);
  } finally {
    if (request === detailRequest) loadingDetail.value = false;
  }
}

function toggle(id) {
  const wasExpanded = selectedId.value === id;
  closeDetail();
  if (wasExpanded) return;
  selectedId.value = id;
  loadDetail(id);
}

async function changeAccess() {
  if (busy.value || loadingDetail.value || !selected.value || !reason.value.trim()) return;
  const { id, is_active: active } = selected.value;
  if (!confirm(active ? 'Заблокувати вхід клієнта та завершити його сеанси?' : 'Відновити доступ клієнта?')) return;
  busy.value = true;
  detailError.value = '';
  try {
    const { data } = await api.patch(`/admin/customers/${id}/access`, {
      active: !active,
      expected_active: active,
      reason: reason.value,
    });
    selected.value = { ...selected.value, ...data };
    customers.value = customers.value.map(customer => customer.id === id ? data : customer);
    reason.value = '';
    await loadDetail(id);
  } catch (error) {
    if (error.response?.status === 409) await loadDetail(id);
    detailError.value = accountError(error);
  } finally {
    busy.value = false;
  }
}

function name(customer) {
  return [customer.first_name, customer.last_name].filter(Boolean).join(' ');
}

onMounted(() => load());
</script>

<template>
  <section class="customer-manager">
    <h2>Клієнти</h2>
    <form class="account-form customer-search" @submit.prevent="search">
      <label>Пошук клієнта<input v-model="query" type="search" maxlength="200" placeholder="Пошта, ім’я або телефон" /></label>
      <button type="submit" :disabled="loading || busy">Знайти клієнта</button>
    </form>
    <p v-if="listError" role="alert" class="account-error">{{ listError }}</p>
    <p v-if="loading" role="status">Завантажуємо клієнтів…</p>
    <p v-else-if="!customers.length && !listError" class="workspace-empty">Клієнтів не знайдено.</p>

    <ul v-if="!loading && customers.length" class="record-list">
      <AccountRecord
        v-for="customer in customers"
        :key="customer.id"
        :expanded="selectedId === customer.id"
        :disabled="busy"
        @toggle="toggle(customer.id)"
      >
        <template #summary><strong>{{ name(customer) || 'Покупець' }}</strong><small>{{ customer.email }}</small></template>
        <template #value>
          <span class="customer-status" :class="{ blocked: !customer.is_active }">
            {{ customer.is_active ? 'Активний' : 'Заблокований' }}
          </span>
        </template>
        <p v-if="detailError" role="alert" class="account-error">{{ detailError }}</p>
        <p v-if="loadingDetail && !selected" role="status">Завантажуємо профіль…</p>
        <template v-if="selected">
          <dl class="customer-fields">
            <div><dt>Ім’я та прізвище</dt><dd>{{ name(selected) || 'Не вказано' }}</dd></div>
            <div><dt>Телефон</dt><dd>{{ selected.phone || 'Не вказано' }}</dd></div>
            <div><dt>Електронна пошта</dt><dd>{{ selected.is_verified ? 'Підтверджена' : 'Не підтверджена' }}</dd></div>
          </dl>
          <div class="customer-detail-grid">
            <div>
              <section class="customer-access">
                <h3>Доступ до кабінету</h3>
                <form class="account-form" @submit.prevent="changeAccess">
                  <label>Причина зміни доступу<textarea v-model="reason" rows="2" maxlength="2000" :disabled="busy" required /></label>
                  <p v-if="selected.is_active">Блокування завершує сеанси клієнта. Замовлення, заявки й повідомлення зберігаються.</p>
                  <button
                    type="submit"
                    :class="{ 'customer-danger': selected.is_active }"
                    :disabled="busy || loadingDetail || !reason.trim()"
                  >{{ selected.is_active ? 'Заблокувати клієнта' : 'Розблокувати клієнта' }}</button>
                </form>
              </section>
              <section aria-label="Історія доступу">
                <h3>Історія доступу</h3>
                <p v-if="!selected.history.length">Змін ще не було.</p>
                <ol v-else class="customer-history">
                  <li v-for="event in selected.history" :key="event.id">
                    <strong>{{ event.active ? 'Доступ відновлено' : 'Заблоковано' }}</strong>
                    <small><time :datetime="event.created_at">{{ new Date(event.created_at).toLocaleString('uk-UA') }}</time> · {{ event.actor }}</small>
                    <p>{{ event.reason }}</p>
                  </li>
                </ol>
              </section>
            </div>
            <section class="customer-chat">
              <h3>Чат із клієнтом</h3>
              <StoreChat :key="selected.id" :account-id="selected.id" />
            </section>
          </div>
        </template>
      </AccountRecord>
    </ul>
    <nav v-if="offset || customers.length === pageSize" class="account-tabs" aria-label="Сторінки клієнтів">
      <button v-if="offset" type="button" :disabled="loading || busy" @click="load(offset - pageSize)">Попередні</button>
      <button v-if="customers.length === pageSize" type="button" :disabled="loading || busy" @click="load(offset + pageSize)">Наступні</button>
    </nav>
  </section>
</template>

<style scoped>
.customer-search {
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  gap: 10px;
  max-width: 620px;
}
.customer-status {
  display: inline-block;
  max-width: 100%;
  padding: 4px 8px;
  border-radius: 6px;
  background: #edf5f0;
  color: #275a3c;
  font-size: .84rem;
  font-weight: 650;
}
.customer-status.blocked { background: #f9eeee; color: #8a3030; }
.customer-fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 140px), 1fr));
  gap: 12px 18px;
  margin: 0 0 22px;
  padding: 14px;
  border-radius: 8px;
  background: #f5f7fa;
}
.customer-fields dt { margin-bottom: 4px; color: var(--workspace-muted, #586677); font-size: .85rem; }
.customer-fields dd { margin: 0; font-weight: 650; }
.customer-detail-grid { display: grid; gap: 20px; }
.customer-detail-grid > * { min-width: 0; }
.customer-detail-grid h3 { margin: 0 0 12px; font-size: 1.04rem; }
.customer-access form { gap: 10px; margin: 0 0 20px; }
.customer-access p { margin: 0; color: var(--workspace-muted, #586677); font-size: .9rem; }
.customer-access button { justify-self: start; }
.customer-access .customer-danger { color: #8a3030; }
.customer-history {
  margin: 0;
  padding-left: 12px;
  list-style: none;
  border-left: 2px solid var(--workspace-line, #dbe2e9);
}
.customer-history li { padding: 5px 0 10px; }
.customer-history small { display: block; margin-top: 4px; }
.customer-history p { margin: 5px 0 0; white-space: pre-wrap; }
.customer-chat { padding-top: 16px; border-top: 1px solid var(--workspace-line, #dbe2e9); }
@media (min-width: 1140px) {
  .customer-detail-grid { grid-template-columns: minmax(0, .95fr) minmax(0, 1.05fr); }
  .customer-chat { padding: 0 0 0 20px; border-top: 0; border-left: 1px solid var(--workspace-line, #dbe2e9); }
}
@media (max-width: 520px) {
  .customer-search { grid-template-columns: 1fr; }
  .customer-search button { justify-self: start; }
}
</style>
