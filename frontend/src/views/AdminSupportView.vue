<script setup>
import { onMounted, reactive, ref } from 'vue';
import api from '../api';
import { accountError } from '../account';
import { repairLabels, repairNext } from '../repairs';
import StoreChat from '../components/StoreChat.vue';
import RepairDetails from '../components/RepairDetails.vue';
const repairs = ref([]); const customers = ref([]); const selected = ref(null); const conversation = ref('');
const offset = ref(0); const customerOffset = ref(0);
const change = reactive({ status: '', estimated_cost: '', note: '' });
const quote = reactive({ estimated_cost: '', note: '' });
const error = ref(''); const busy = ref(false);
async function load() {
  try {
    const [r, c] = await Promise.all([api.get('/admin/repairs', { params: { offset: offset.value } }), api.get('/admin/conversations', { params: { offset: customerOffset.value } })]);
    repairs.value = r.data; customers.value = c.data;
  } catch (err) { error.value = accountError(err); }
}
async function select(id) {
  try { selected.value = (await api.get(`/admin/repairs/${id}`)).data; change.status = ''; change.note = ''; change.estimated_cost = ''; }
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
</script>
<template>
  <section class="account-page">
    <router-link to="/admin">← Керування магазином</router-link><h1>Ремонт і чат із клієнтами</h1>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <button @click="load(); selected && select(selected.id)">Оновити</button>
    <h2>Заявки на ремонт</h2>
    <div class="account-tabs"><button v-for="repair in repairs" :key="repair.id" @click="select(repair.id)">#{{ repair.id }} {{ repair.device_name }} · {{ repairLabels[repair.status] || repair.status }}{{ repair.call_me ? ' · Зателефонувати' : '' }}</button></div>
    <div class="account-tabs"><button v-if="offset" @click="offset -= 50; load()">Новіші</button><button v-if="repairs.length === 50" @click="offset += 50; load()">Старіші</button></div>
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
        <p>Прийняття заявки потребує погодження ціни клієнтом до відправлення. Скасування за телефонним зверненням доступне до відправлення пристрою; пізніші випадки ще потребують правил.</p>
        <button class="account-primary" :disabled="busy">Зберегти та повідомити в чаті</button>
      </form>
    </template>
    <h2>Розмови з клієнтами</h2>
    <div class="account-tabs"><button v-for="customer in customers" :key="customer.account_id" @click="conversation = customer.account_id">{{ customer.name || customer.email }}</button></div>
    <div class="account-tabs"><button v-if="customerOffset" @click="customerOffset -= 50; load()">Попередні</button><button v-if="customers.length === 50" @click="customerOffset += 50; load()">Наступні</button></div>
    <StoreChat v-if="conversation" :key="conversation" :account-id="conversation" />
  </section>
</template>
