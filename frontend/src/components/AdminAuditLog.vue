<script setup>
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue';
import api from '../api';
import { accountError } from '../account';
import { repairLabels } from '../repairs';

const actions = {
  published: 'Опубліковано',
  updated: 'Змінено',
  deleted: 'Видалено',
  status_changed: 'Статус змінено',
  status_overridden: 'Статус змінено вручну',
  message_sent: 'Надіслано повідомлення',
  viewed: 'Переглянуто',
  customer_signed_in: 'Вхід покупця під час сесії адміністратора',
};
const resources = {
  product: 'Товар', category: 'Категорія', platform: 'Платформа', gallery: 'Галерея товару',
  order: 'Замовлення', repair: 'Ремонт', conversation: 'Чат', account: 'Обліковий запис покупця',
};
const fields = {
  name: 'Назва', category_id: 'Категорія', platform_id: 'Платформа', description: 'Опис',
  specifications: 'Характеристики', price: 'Ціна', discount_price: 'Ціна зі знижкою',
  stock: 'Залишок', is_used: 'Вживаний товар', photos: 'Фотографії', main_photo: 'Головне фото',
  is_active: 'Доступ покупця', status: 'Статус', estimated_cost: 'Вартість ремонту',
  quote_approved: 'Вартість погоджено', order_id: 'Замовлення',
};
const dateTime = new Intl.DateTimeFormat('uk-UA', { dateStyle: 'short', timeStyle: 'medium' });
const filters = reactive({ resource: '', action: '', search: '' });
const entries = ref([]);
const nextBefore = ref(null);
const busy = ref(true);
const error = ref('');
let request;
let appliedFilters = {};

function showValue(field, value) {
  if (value == null || value === '') return '—';
  if (field === 'status') return repairLabels[value] ?? value;
  if (field === 'is_active') return value ? 'Активний' : 'Заблокований';
  if (typeof value === 'boolean') return value ? 'Так' : 'Ні';
  if (Array.isArray(value)) return value.join(', ') || '—';
  return value;
}

async function load(before = null) {
  request?.abort();
  const controller = new AbortController();
  request = controller;
  busy.value = true;
  error.value = '';
  if (before === null) {
    entries.value = [];
    nextBefore.value = null;
  }
  try {
    const { data } = await api.get('/admin/audit', { params: { ...appliedFilters, before }, signal: controller.signal });
    if (request !== controller) return;
    entries.value = [...entries.value, ...data.items];
    nextBefore.value = data.next_before;
  } catch (err) {
    if (!controller.signal.aborted) error.value = accountError(err);
  } finally {
    if (request === controller) busy.value = false;
  }
}

function applyFilters() {
  appliedFilters = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));
  load();
}

onMounted(applyFilters);
onBeforeUnmount(() => request?.abort());
</script>

<template>
  <section class="audit-log" aria-labelledby="audit-heading">
    <h2 id="audit-heading">Журнал дій</h2>
    <form class="audit-filters" @submit.prevent="applyFilters">
      <label>
        Пошук
        <input v-model.trim="filters.search" type="search" placeholder="Логін, email або ID" maxlength="120" />
      </label>
      <label>
        Об’єкт
        <select v-model="filters.resource">
          <option value="">Усі об’єкти</option>
          <option v-for="(label, key) in resources" :key="key" :value="key">{{ label }}</option>
        </select>
      </label>
      <label>
        Дія
        <select v-model="filters.action">
          <option value="">Усі дії</option>
          <option v-for="(label, key) in actions" :key="key" :value="key">{{ label }}</option>
        </select>
      </label>
      <button type="submit" class="workspace-secondary">Застосувати</button>
    </form>

    <p v-if="error" role="alert" class="audit-error">{{ error }}</p>
    <p v-else-if="busy" role="status">Завантаження журналу…</p>
    <p v-else-if="!entries.length" role="status">Записів за цими фільтрами немає.</p>

    <ul v-if="entries.length" class="audit-list" aria-label="Записи журналу">
      <li v-for="entry in entries" :key="entry.id">
        <div class="audit-entry">
          <div>
            <strong>{{ actions[entry.action] }}</strong>
            <span class="audit-object">
              {{ resources[entry.resource_type] }} · {{ entry.resource_label || entry.resource_id }}
            </span>
            <span v-if="entry.account_id" class="audit-account">
              Покупець · {{ entry.account_email || entry.account_id }}
            </span>
          </div>
          <div class="audit-meta">
            <span>{{ entry.actor }}</span>
            <time :datetime="entry.created_at">{{ dateTime.format(new Date(entry.created_at)) }}</time>
          </div>
        </div>
        <details v-if="entry.changes" class="audit-changes">
          <summary>Що змінилося</summary>
          <dl>
            <div v-for="(values, field) in entry.changes" :key="field">
              <dt>{{ fields[field] ?? field }}</dt>
              <dd>
                <span>{{ showValue(field, values[0]) }}</span>
                <span aria-hidden="true">→</span>
                <span>{{ showValue(field, values[1]) }}</span>
              </dd>
            </div>
          </dl>
        </details>
      </li>
    </ul>
    <button v-if="nextBefore" type="button" class="workspace-secondary" :disabled="busy"
            @click="load(nextBefore)">Завантажити ще</button>
  </section>
</template>

<style scoped>
.audit-log {
  display: grid;
  gap: 18px;
  min-width: 0;
  padding: clamp(14px, 3vw, 24px);
  border: 1px solid var(--workspace-line, #dbe2e9);
  border-radius: 8px !important;
  background: var(--workspace-surface, white);
}
.audit-log h2 { margin: 0; font-size: 1.32rem; }
.audit-filters {
  display: grid;
  grid-template-columns: minmax(140px, 1.4fr) repeat(2, minmax(112px, 1fr)) auto;
  align-items: end;
  gap: 10px;
}
.audit-filters label { display: grid; gap: 5px; min-width: 0; font-size: .875rem; font-weight: 650; }
.audit-filters :is(input, select) {
  min-height: 42px;
  min-width: 0;
  width: 100%;
  padding: 6px 9px;
  border: 1px solid var(--workspace-control, #8593a4);
  border-radius: 5px !important;
  background: white;
  font: inherit;
}
.audit-error { color: #92211b; }
.audit-list { list-style: none; padding: 0; }
.audit-list li { padding: 12px 0; border-top: 1px solid var(--workspace-line, #dbe2e9); }
.audit-entry { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px 16px; }
.audit-entry > div { min-width: 0; overflow-wrap: anywhere; }
.audit-object, .audit-account, .audit-meta time { display: block; color: var(--workspace-muted, #536274); }
.audit-object, .audit-account, .audit-meta { font-size: .875rem; }
.audit-meta { text-align: right; }
.audit-changes { margin-top: 8px; }
.audit-changes summary { width: fit-content; padding: 4px 0; color: #83330f; cursor: pointer; }
.audit-changes dl { display: grid; gap: 10px; padding: 12px; background: var(--workspace-paper, #f3f5f7); }
.audit-changes dt { font-weight: 650; }
.audit-changes dd { display: flex; flex-wrap: wrap; gap: 4px 8px; margin: 2px 0 0; overflow-wrap: anywhere; }
.audit-log > button { justify-self: start; }
@media (max-width: 760px) {
  .audit-filters { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .audit-meta { text-align: left; }
}
@media (max-width: 420px) {
  .audit-filters { grid-template-columns: minmax(0, 1fr); }
}
</style>
