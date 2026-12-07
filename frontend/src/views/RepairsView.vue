<script setup>
import { onMounted, reactive, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import { followRepair } from '../repairFeed';
import { account, customerApi, accountError } from '../account';
import { repairLabels } from '../repairs';
import RepairDetails from '../components/RepairDetails.vue';
defineProps({ embedded: Boolean });
const showForm = ref(false);
const loading = ref(true);
const form = reactive({ device_name: '', issue_description: '', phone: account.value?.phone || '', call_me: false });
const repairs = ref([]);
const selected = ref(null);
const error = ref('');
const busy = ref(false);
const offset = ref(0);
const route = useRoute();
let detailRequest = 0;
async function load() {
  loading.value = true; error.value = '';
  try { repairs.value = (await customerApi.get('/account/repairs', { params: { offset: offset.value } })).data; }
  catch (err) { error.value = accountError(err); }
  finally { loading.value = false; }
}
async function select(id) {
  const request = ++detailRequest;
  selected.value = null; error.value = '';
  try { const { data } = await customerApi.get(`/account/repairs/${id}`); if (request === detailRequest) selected.value = data; }
  catch (err) { if (request === detailRequest) error.value = accountError(err); }
}
async function submit() {
  if (busy.value) return;
  busy.value = true; error.value = '';
  try {
    const { data } = await customerApi.post('/account/repairs', form);
    form.device_name = ''; form.issue_description = ''; offset.value = 0; showForm.value = false;
    await load(); await select(data.id);
  } catch (err) { error.value = accountError(err); }
  finally { busy.value = false; }
}
watch([() => selected.value?.id, () => route.query.transport], ([id, mode], _, cleanup) => {
  if (!id) return;
  cleanup(followRepair(id, selected.value.revision, mode, async signal => {
    const { data } = await customerApi.get(`/account/repairs/${id}`, { signal });
    if (signal.aborted || selected.value?.id !== id || data.revision < selected.value.revision) return;
    selected.value = data;
    repairs.value = repairs.value.map(row => row.id === id ? data : row);
  }, err => {
    if (selected.value?.id !== id) return;
    selected.value = null;
    repairs.value = repairs.value.filter(row => row.id !== id);
    error.value = accountError(err);
  }));
});
onMounted(load);
</script>
<template>
  <section :class="embedded ? 'repairs-panel' : 'account-page'">
    <component :is="embedded ? 'h2' : 'h1'">Мої заявки на ремонт</component>
    <p>Опишіть несправність, отримайте пропозицію магазину й відстежуйте ремонт тут.</p>
    <router-link v-if="!embedded" to="/account?section=repairs">Мій кабінет</router-link>
    <button class="account-primary" :aria-expanded="showForm" @click="showForm = !showForm">{{ showForm ? 'Закрити форму' : 'Подати заявку на ремонт' }}</button>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <form v-if="showForm" class="account-form" @submit.prevent="submit">
      <label>Назва пристрою<input v-model="form.device_name" maxlength="255" required /></label>
      <label>Опишіть несправність<textarea v-model="form.issue_description" maxlength="5000" rows="4" required /></label>
      <label><span><input style="width:auto" type="checkbox" v-model="form.call_me" /> Зателефонуйте мені — хочу поговорити з експертом</span></label>
      <label>Телефон {{ form.call_me ? '(обов’язково)' : '(необов’язково)' }}<input v-model="form.phone" type="tel" autocomplete="tel" maxlength="20" :required="form.call_me" /></label>
      <button class="account-primary" :disabled="busy">{{ busy ? 'Надсилання…' : 'Надіслати заявку' }}</button>
    </form>
    <p v-if="loading" role="status">Завантажуємо заявки…</p>
    <p v-else-if="!repairs.length && !error" class="empty-account">Заявок ще немає. Якщо техніка потребує допомоги, подайте першу заявку.</p>
    <div class="record-list"><button v-for="repair in repairs" :key="repair.id" :aria-pressed="selected?.id === repair.id" @click="select(repair.id)"><span><strong>#{{ repair.id }} {{ repair.device_name }}</strong><small>{{ new Date(repair.created_at).toLocaleDateString('uk-UA') }}</small></span><span class="record-status">{{ repairLabels[repair.status] || repair.status }}</span></button></div>
    <div class="account-tabs"><button v-if="offset" :disabled="loading || busy" @click="offset -= 50; load()">Новіші</button><button v-if="repairs.length === 50" :disabled="loading || busy" @click="offset += 50; load()">Старіші</button></div>
    <section v-if="selected" class="record-detail"><button @click="selected = null">Закрити деталі</button><RepairDetails :repair="selected" @updated="select(selected.id); load()" /></section>
  </section>
</template>
