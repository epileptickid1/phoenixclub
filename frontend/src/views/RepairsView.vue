<script setup>
import { onMounted, reactive, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import { followRepair } from '../repairFeed';
import { account, customerApi, accountError } from '../account';
import { repairLabels } from '../repairs';
import AccountRecord from '../components/AccountRecord.vue';
import RepairDetails from '../components/RepairDetails.vue';
defineProps({ embedded: Boolean });
const showForm = ref(false);
const loading = ref(true);
const form = reactive({ device_name: '', issue_description: '', phone: account.value?.phone || '', call_me: false });
const repairs = ref([]);
const expandedId = ref(null);
const selected = ref(null);
const error = ref('');
const detailError = ref('');
const loadingDetail = ref(false);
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
  if (expandedId.value !== id) return;
  const request = ++detailRequest;
  loadingDetail.value = true;
  detailError.value = '';
  try {
    const { data } = await customerApi.get(`/account/repairs/${id}`);
    if (request === detailRequest && (!selected.value || data.revision >= selected.value.revision)) {
      selected.value = data;
      repairs.value = repairs.value.map(row => row.id === id ? data : row);
    }
  } catch (err) {
    if (request === detailRequest) detailError.value = accountError(err);
  } finally {
    if (request === detailRequest) loadingDetail.value = false;
  }
}
function closeDetail() {
  detailRequest++;
  expandedId.value = null;
  selected.value = null;
  detailError.value = '';
  loadingDetail.value = false;
}
function toggle(id) {
  const wasExpanded = expandedId.value === id;
  closeDetail();
  if (wasExpanded) return;
  expandedId.value = id;
  select(id);
}
function changePage(nextOffset) {
  closeDetail();
  offset.value = nextOffset;
  load();
}
async function submit() {
  if (busy.value) return;
  busy.value = true; error.value = '';
  try {
    const { data } = await customerApi.post('/account/repairs', form);
    form.device_name = ''; form.issue_description = ''; offset.value = 0; showForm.value = false;
    closeDetail();
    await load();
    expandedId.value = data.id;
    await select(data.id);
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
    closeDetail();
    repairs.value = repairs.value.filter(row => row.id !== id);
    error.value = accountError(err);
  }));
});
onMounted(load);
</script>
<template>
  <section :class="embedded ? 'repairs-panel' : 'account-page'">
    <div class="repairs-header">
      <div>
        <component :is="embedded ? 'h2' : 'h1'">Мої заявки на ремонт</component>
        <router-link v-if="!embedded" to="/account?section=repairs">Мій кабінет</router-link>
      </div>
      <button type="button" class="account-primary" :aria-expanded="showForm" @click="showForm = !showForm">{{ showForm ? 'Закрити форму' : 'Подати заявку на ремонт' }}</button>
    </div>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <form v-if="showForm" class="account-form" @submit.prevent="submit">
      <label>Назва пристрою<input v-model="form.device_name" maxlength="255" required /></label>
      <label>Опишіть несправність<textarea v-model="form.issue_description" maxlength="5000" rows="4" required /></label>
      <label><span><input style="width:auto" type="checkbox" v-model="form.call_me" /> Зателефонуйте мені — хочу поговорити з експертом</span></label>
      <label>Телефон {{ form.call_me ? '(обов’язково)' : '(необов’язково)' }}<input v-model="form.phone" type="tel" autocomplete="tel" maxlength="20" :required="form.call_me" /></label>
      <button class="account-primary" :disabled="busy">{{ busy ? 'Надсилання…' : 'Надіслати заявку' }}</button>
    </form>
    <p v-if="loading" role="status">Завантажуємо заявки…</p>
    <p v-else-if="!repairs.length && !error" class="workspace-empty">Заявок ще немає. Подайте заявку, якщо техніка потребує ремонту.</p>
    <ul v-if="!loading && repairs.length" class="record-list">
      <AccountRecord
        v-for="repair in repairs"
        :key="repair.id"
        :expanded="expandedId === repair.id"
        :disabled="busy"
        @toggle="toggle(repair.id)"
      >
        <template #summary>
          <strong>#{{ repair.id }} {{ repair.device_name }}</strong>
          <small>{{ new Date(repair.created_at).toLocaleDateString('uk-UA') }}</small>
        </template>
        <template #value><span class="record-status">{{ repairLabels[repair.status] || repair.status }}</span></template>
        <p v-if="detailError" role="alert" class="account-error">{{ detailError }}</p>
        <p v-if="loadingDetail && !selected" role="status">Завантажуємо заявку…</p>
        <RepairDetails v-if="selected" :repair="selected" @updated="select(repair.id)" />
      </AccountRecord>
    </ul>
    <nav v-if="offset || repairs.length === 50" class="account-tabs" aria-label="Сторінки заявок">
      <button v-if="offset" type="button" :disabled="loading || busy" @click="changePage(offset - 50)">Новіші</button>
      <button v-if="repairs.length === 50" type="button" :disabled="loading || busy" @click="changePage(offset + 50)">Старіші</button>
    </nav>
  </section>
</template>

<style scoped>
.repairs-header { display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: wrap; gap: 12px 18px; }
.repairs-header .account-primary { flex: none; }
.account-page .repairs-header a { display: inline-block; margin-right: 12px; }
</style>
