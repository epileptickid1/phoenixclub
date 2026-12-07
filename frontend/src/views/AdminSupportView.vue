<script setup>
import { onMounted, reactive, ref } from 'vue';
import api from '../api';
import { accountError } from '../account';
import { repairLabels, repairNext } from '../repairs';
import StoreChat from '../components/StoreChat.vue';
import RepairDetails from '../components/RepairDetails.vue';
const props = defineProps({ embedded: Boolean, mode: { type: String, default: 'all' } });
const repairs = ref([]); const customers = ref([]); const selected = ref(null); const conversation = ref('');
const offset = ref(0); const customerOffset = ref(0);
const change = reactive({ status: '', estimated_cost: '', note: '' });
const quote = reactive({ estimated_cost: '', note: '' });
const override = reactive({ status: '', note: '' });
const showOverride = ref(false);
const error = ref(''); const busy = ref(false);
const loading = ref(false);
const statusFilter = ref('');
async function load() {
  loading.value = true; error.value = '';
  try {
    if (props.mode !== 'chat') repairs.value = (await api.get('/admin/repairs', { params: { offset: offset.value, status: statusFilter.value || undefined } })).data;
    if (props.mode !== 'repairs') customers.value = (await api.get('/admin/conversations', { params: { offset: customerOffset.value } })).data;
  } catch (err) { error.value = accountError(err); }
  finally { loading.value = false; }
}
async function select(id) {
  try { selected.value = (await api.get(`/admin/repairs/${id}`)).data; change.status = ''; change.note = ''; change.estimated_cost = ''; override.status = ''; override.note = ''; showOverride.value = false; }
  catch (err) { error.value = accountError(err); }
}
async function save() {
  if (busy.value) return;
  busy.value = true; error.value = '';
  try {
    await api.patch(`/admin/repairs/${selected.value.id}`, { status: change.status, note: change.note,
      estimated_cost: change.status === 'accepted' ? change.estimated_cost : null, revision: selected.value.revision });
    await select(selected.value.id); await load();
  } catch (err) { error.value = accountError(err); }
  finally { busy.value = false; }
}
onMounted(load);
async function reviseQuote() {
  if (busy.value) return;
  busy.value = true; error.value = '';
  try {
    await api.patch(`/admin/repairs/${selected.value.id}/quote`, { ...quote, revision: selected.value.revision });
    quote.note = ''; quote.estimated_cost = ''; await select(selected.value.id); await load();
  } catch (err) { error.value = accountError(err); }
  finally { busy.value = false; }
}
async function overrideStatus() {
  if (busy.value) return;
  busy.value = true; error.value = '';
  try {
    await api.patch(`/admin/repairs/${selected.value.id}/status-override`, { ...override, revision: selected.value.revision });
    await select(selected.value.id); await load();
  } catch (err) { error.value = accountError(err); }
  finally { busy.value = false; }
}
</script>
<template>
  <section class="account-page" :class="{ embedded }">
    <template v-if="!embedded"><router-link to="/admin?tab=repairs">← Керування магазином</router-link><h1>Ремонт і чат із клієнтами</h1></template>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <button :disabled="loading || busy" @click="load(); selected && select(selected.id)">Оновити</button>
    <template v-if="mode !== 'chat'">
    <h2>Заявки на ремонт</h2>
    <label class="repair-filter">Статус заявки<select v-model="statusFilter" @change="offset = 0; load()"><option value="">Усі статуси</option><option v-for="(label, key) in repairLabels" :key="key" :value="key">{{ label }}</option></select></label>
    <p v-if="loading" role="status">Завантаження заявок…</p>
    <p v-else-if="!repairs.length">Заявок за цим фільтром немає.</p>
    <div v-else class="table-responsive">
      <table class="repair-table">
        <thead><tr><th>№ / Пристрій</th><th>Дата</th><th>Клієнт</th><th>Контакт</th><th>Статус</th><th>Пропозиція</th></tr></thead>
        <tbody><tr v-for="repair in repairs" :key="repair.id">
          <td><button @click="select(repair.id)">#{{ repair.id }} {{ repair.device_name }}</button></td>
          <td>{{ new Date(repair.created_at).toLocaleDateString('uk-UA') }}</td>
          <td>{{ repair.customer_name || 'Не вказано' }}</td>
          <td>{{ repair.phone || repair.customer_email }}<strong v-if="repair.call_me" class="callback">Просить зателефонувати</strong></td>
          <td>{{ repairLabels[repair.status] || repair.status }}</td>
          <td>{{ repair.estimated_cost == null ? 'Ще немає' : `${Number(repair.estimated_cost).toFixed(2)} ₴` }}<br v-if="repair.estimated_cost != null" /><span v-if="repair.estimated_cost != null">{{ repair.quote_approved ? 'Погоджено' : 'Очікує погодження' }}</span></td>
        </tr></tbody>
      </table>
    </div>
    <div class="account-tabs"><button v-if="offset" :disabled="loading" @click="offset -= 50; load()">Новіші</button><button v-if="repairs.length === 50" :disabled="loading" @click="offset += 50; load()">Старіші</button></div>
    <template v-if="selected">
      <RepairDetails :repair="selected" admin />
      <button v-if="selected.account_id" @click="conversation = selected.account_id">Відкрити чат цього клієнта</button>
      <form v-if="['accepted','in_transit_to_center','under_repair'].includes(selected.status)" class="account-form" @submit.prevent="reviseQuote">
        <h3>Змінити пропозицію</h3><p>Зміна ціни скасує попереднє погодження. Роботу слід призупинити до нового погодження клієнтом.</p>
        <label>Нова вартість, ₴<input v-model="quote.estimated_cost" type="number" min="0" max="99999999.99" step="0.01" required /></label>
        <label>Причина для клієнта<textarea v-model="quote.note" maxlength="2000" required /></label>
        <button :disabled="busy">Надіслати нову пропозицію</button>
      </form>
      <form v-if="repairNext[selected.status]?.length" class="account-form" @submit.prevent="save">
        <label>Наступний статус<select v-model="change.status" required><option value="" disabled>Оберіть статус</option><option v-for="status in repairNext[selected.status]" :key="status" :value="status" :disabled="['in_transit_to_center','under_repair','in_transit_to_customer'].includes(status) && !selected.quote_approved">{{ repairLabels[status] }}</option></select></label>
        <label v-if="change.status === 'accepted'">Запропонована вартість, ₴<input type="number" min="0" max="99999999.99" step="0.01" v-model="change.estimated_cost" required /></label>
        <label>Повідомлення клієнту / причина<textarea v-model="change.note" maxlength="2000" :required="['rejected','cancelled'].includes(change.status)" /></label>
        <p>Звичайний перехід до відправлення потребує погодження ціни клієнтом. Для винятків використайте ручну зміну статусу нижче.</p>
        <button class="account-primary" :disabled="busy">Зберегти та повідомити в чаті</button>
      </form>
      <button :aria-expanded="showOverride" :disabled="busy" @click="showOverride = !showOverride">Змінити статус вручну</button>
      <form v-if="showOverride" class="account-form override-form" @submit.prevent="overrideStatus">
        <h3>Ручна зміна статусу</h3>
        <p>Для виправлень і виняткових обставин доступний будь-який статус. Причина збережеться в історії та чаті клієнта. Ціна й погодження клієнта залишаться окремими даними.</p>
        <label>Новий статус<select v-model="override.status" required><option value="" disabled>Оберіть статус</option><option v-for="(label, status) in repairLabels" :key="status" :value="status" :disabled="status === selected.status">{{ label }}</option></select></label>
        <label>Причина ручної зміни<textarea v-model="override.note" maxlength="2000" required /></label>
        <button class="account-primary" :disabled="busy || !override.note.trim()">Підтвердити ручну зміну</button>
      </form>
    </template>
    </template>
    <template v-if="mode !== 'repairs'">
    <h2>Розмови з клієнтами</h2>
    <div class="account-tabs"><button v-for="customer in customers" :key="customer.account_id" @click="conversation = customer.account_id">{{ customer.name || customer.email }}</button></div>
    <div class="account-tabs"><button v-if="customerOffset" @click="customerOffset -= 50; load()">Попередні</button><button v-if="customers.length === 50" @click="customerOffset += 50; load()">Наступні</button></div>
    </template>
    <StoreChat v-if="conversation" :key="conversation" :account-id="conversation" />
  </section>
</template>
<style scoped>
.embedded { margin: 0; max-width: none; }
h2 { margin: 24px 0 16px; }
.repair-filter { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin: 18px 0; }
.repair-filter select { padding: 10px; font: inherit; }
.table-responsive { overflow-x: auto; }
.repair-table { width: 100%; border-collapse: collapse; }
.repair-table th, .repair-table td { padding: 12px; border-bottom: 1px solid var(--border); text-align: left; font-size: .85rem; }
.repair-table th { background: #f9fafb; }
.callback { display: block; margin-top: 6px; }
.override-form { padding: 20px; border: 2px solid var(--accent-orange); }
</style>
