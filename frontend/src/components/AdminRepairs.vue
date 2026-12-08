<script setup>
import { nextTick, ref, watch } from 'vue';
import api from '../api';
import { accountError } from '../account';
import { repairLabels, repairNext } from '../repairs';
import { useAdminRecordDetails } from '../useAdminRecordDetails';
import AdminRecord from './AdminRecord.vue';
import AdminStatusSelect from './AdminStatusSelect.vue';
import RepairDetails from './RepairDetails.vue';
import StoreChat from './StoreChat.vue';

const approvalRequired = ['in_transit_to_center', 'under_repair', 'in_transit_to_customer'];
const reasonRequired = ['rejected', 'cancelled'];
const quoteStatuses = ['accepted', 'in_transit_to_center', 'under_repair'];
const pageSize = 50;

const repairs = ref([]);
const offset = ref(0);
const statusFilter = ref('');
const reload = ref(0);
const loading = ref(true);
const listError = ref('');
const savingId = ref(null);
const changeError = ref(null);
const action = ref(null);
const actionForm = ref(null);
const quote = ref({ estimated_cost: '', note: '' });
const showChat = ref(false);
const { expandedId, detail, detailError, loadingDetail, refreshDetail } = useAdminRecordDetails('/admin/repairs');

watch([offset, statusFilter, reload], async (_, __, onCleanup) => {
  const controller = new AbortController();
  const { signal } = controller;
  onCleanup(() => controller.abort());
  loading.value = true;
  listError.value = '';
  try {
    const params = { offset: offset.value, status: statusFilter.value || undefined };
    const { data } = await api.get('/admin/repairs', { params, signal });
    if (signal.aborted) return;
    if (!data.length && offset.value > 0) { offset.value -= pageSize; return; }
    repairs.value = data;
    if (!data.some(repair => repair.id === expandedId.value)) select(null);
  } catch (error) {
    if (!signal.aborted) listError.value = accountError(error);
  } finally {
    if (!signal.aborted) loading.value = false;
  }
}, { immediate: true });

function select(id) {
  expandedId.value = id;
  action.value = null;
  showChat.value = false;
  quote.value = { estimated_cost: '', note: '' };
}

function pageBy(change) {
  select(null);
  changeError.value = null;
  offset.value += change;
}

function refresh() {
  reload.value++;
  if (expandedId.value !== null) refreshDetail();
}

function chooseStatus(repair, status) {
  if (savingId.value !== null) return;
  const manual = status === 'override';
  if (manual || status === 'accepted' || reasonRequired.includes(status)) {
    if (expandedId.value !== repair.id) select(repair.id);
    action.value = { id: repair.id, revision: repair.revision, manual, status: manual ? '' : status,
      estimated_cost: '', note: '' };
    nextTick(() => actionForm.value?.querySelector('select, input, textarea')?.focus());
    return;
  }
  if (action.value?.id === repair.id) action.value = null;
  save(repair.id, '', { status, revision: repair.revision });
}

async function save(id, path, body) {
  if (savingId.value !== null) return false;
  savingId.value = id;
  changeError.value = null;
  try {
    const { data } = await api.patch(`/admin/repairs/${id}${path}`, body);
    const row = repairs.value.find(repair => repair.id === id);
    if (row) Object.assign(row, data);
    if (statusFilter.value) reload.value++;
    if (expandedId.value === id) refreshDetail();
    return true;
  } catch (error) {
    changeError.value = { id, message: accountError(error) };
    if (error.response?.status === 409) {
      if (action.value?.id === id) action.value = null;
      refresh();
    }
    return false;
  } finally {
    savingId.value = null;
  }
}

async function submitStatus() {
  const pending = action.value;
  if (!pending) return;
  const { id, manual, status, revision, estimated_cost, note } = pending;
  const body = { status, revision, note: note.trim() };
  if (!manual && status === 'accepted') body.estimated_cost = estimated_cost;
  if (await save(id, manual ? '/status-override' : '', body) && action.value === pending) action.value = null;
}

async function reviseQuote(repair) {
  if (await save(repair.id, '/quote', { ...quote.value, revision: repair.revision }) && expandedId.value === repair.id) {
    quote.value = { estimated_cost: '', note: '' };
  }
}
</script>

<template>
  <section aria-label="Заявки на ремонт" class="admin-records">
    <div class="repair-controls">
      <h2>Заявки на ремонт</h2>
      <label>Статус заявки
        <select v-model="statusFilter" :disabled="savingId !== null"
          @change="select(null); offset = 0; changeError = null">
          <option value="">Усі статуси</option>
          <option v-for="(label, status) in repairLabels" :key="status" :value="status">{{ label }}</option>
        </select>
      </label>
      <button type="button" class="workspace-secondary" :disabled="loading || savingId !== null" @click="refresh">Оновити</button>
    </div>
    <p v-if="listError" role="alert" class="account-error">{{ listError }}</p>
    <p v-if="loading && !repairs.length" role="status">Завантажуємо заявки…</p>
    <p v-else-if="!repairs.length && !listError" class="empty-account">Заявок за цим фільтром немає.</p>
    <ul v-if="repairs.length" class="admin-record-list" role="list">
      <AdminRecord v-for="repair in repairs" :key="repair.id"
        :title="`#${repair.id} ${repair.device_name}`" :date="repair.created_at"
        :customer="repair.customer_name" amount-label="Пропозиція"
        :expanded="expandedId === repair.id"
        @toggle="select(expandedId === repair.id ? null : repair.id)">
        <template #contact>
          <small v-if="repair.phone">{{ repair.phone }}</small>
          <small v-if="repair.customer_email">{{ repair.customer_email }}</small>
          <small v-if="repair.call_me" class="callback">Просить зателефонувати</small>
        </template>
        <template #amount>
          <template v-if="repair.estimated_cost != null">
            <strong>{{ Number(repair.estimated_cost).toFixed(2) }} ₴</strong>
            <small>{{ repair.quote_approved ? 'Погоджено' : 'Очікує погодження' }}</small>
          </template>
          <small v-else>Ще немає</small>
        </template>
        <template #status>
          <AdminStatusSelect :status="repair.status" :label="`Статус ремонту #${repair.id}`"
            :disabled="loading || savingId !== null" @change="chooseStatus(repair, $event)">
            <option :value="repair.status">{{ repairLabels[repair.status] || repair.status }}</option>
            <option v-for="status in repairNext[repair.status]" :key="status" :value="status"
              :disabled="approvalRequired.includes(status) && !repair.quote_approved">
              {{ repairLabels[status] }}{{ approvalRequired.includes(status) && !repair.quote_approved ? ' · після погодження' : '' }}
            </option>
            <option value="override">Ручна зміна статусу…</option>
          </AdminStatusSelect>
          <small v-if="savingId === repair.id" role="status">Зберігаємо…</small>
        </template>

        <form v-if="action?.id === repair.id" :ref="element => { if (element) actionForm = element }"
          class="account-form status-form" @submit.prevent="submitStatus">
          <h3>{{ action.manual ? 'Ручна зміна статусу' : repairLabels[action.status] }}</h3>
          <label v-if="action.manual">Новий статус
            <select v-model="action.status" required>
              <option disabled value="">Оберіть статус</option>
              <option v-for="(label, status) in repairLabels" :key="status" :value="status"
                :disabled="status === repair.status">{{ label }}</option>
            </select>
          </label>
          <label v-if="!action.manual && action.status === 'accepted'">Запропонована вартість, ₴
            <input v-model="action.estimated_cost" type="number" min="0" max="99999999.99" step="0.01" required />
          </label>
          <label>{{ action.manual ? 'Причина ручної зміни' : 'Повідомлення клієнту / причина' }}
            <textarea v-model="action.note" maxlength="2000"
              :required="action.manual || reasonRequired.includes(action.status)" />
          </label>
          <p v-if="action.manual">Причина збережеться в історії та чаті. Погодження ціни залишається за клієнтом.</p>
          <div class="repair-actions">
            <button type="submit" class="account-primary"
              :disabled="savingId !== null || !action.status || ((action.manual || reasonRequired.includes(action.status)) && !action.note.trim())">
              {{ action.manual ? 'Підтвердити ручну зміну' : 'Зберегти та повідомити в чаті' }}
            </button>
            <button type="button" class="workspace-secondary" :disabled="savingId !== null" @click="action = null">Скасувати</button>
          </div>
        </form>
        <p v-if="detailError" role="alert" class="account-error">{{ detailError }}</p>
        <button v-if="detailError" type="button" class="workspace-secondary" @click="refreshDetail">Повторити завантаження</button>
        <p v-if="loadingDetail && detail?.id !== repair.id" role="status">Завантажуємо деталі…</p>
        <template v-if="detail?.id === repair.id">
          <RepairDetails :repair="detail" admin />
          <details v-if="quoteStatuses.includes(detail.status)" class="quote-editor">
            <summary>Змінити пропозицію</summary>
            <form class="account-form" @submit.prevent="reviseQuote(detail)">
              <label>Нова вартість, ₴<input v-model="quote.estimated_cost" type="number" min="0" max="99999999.99" step="0.01" required /></label>
              <label>Причина для клієнта<textarea v-model="quote.note" maxlength="2000" required /></label>
              <p>Після зміни ціни робота призупиниться до погодження клієнтом.</p>
              <button type="submit" class="account-primary" :disabled="savingId !== null || !quote.note.trim()">Надіслати нову пропозицію</button>
            </form>
          </details>
          <button v-if="detail.account_id" type="button" class="workspace-secondary"
            :aria-expanded="showChat" @click="showChat = !showChat">
            {{ showChat ? 'Згорнути чат' : 'Відкрити чат цього клієнта' }}
          </button>
          <StoreChat v-if="showChat && detail.account_id" :key="detail.account_id" :account-id="detail.account_id" />
        </template>
        <template #feedback>
          <p v-if="changeError?.id === repair.id" role="alert" class="admin-record-feedback account-error">{{ changeError.message }}</p>
        </template>
      </AdminRecord>
    </ul>
    <nav v-if="offset || repairs.length === pageSize" aria-label="Сторінки заявок на ремонт" class="repair-pagination">
      <button v-if="offset" type="button" class="workspace-secondary"
        :disabled="loading || savingId !== null" @click="pageBy(-pageSize)">Новіші</button>
      <button v-if="repairs.length === pageSize" type="button" class="workspace-secondary"
        :disabled="loading || savingId !== null" @click="pageBy(pageSize)">Старіші</button>
    </nav>
  </section>
</template>

<style scoped>
.admin-record-list { display: grid; gap: 10px; margin: 0 0 16px; padding: 0; }
.repair-controls { display: flex; flex-wrap: wrap; align-items: end; gap: 12px; margin-bottom: 16px; }
.repair-controls h2 { flex: 1 0 auto; margin: 0; font-size: 1.18rem; line-height: 1.35; }
.repair-controls label { display: grid; gap: 5px; font-size: .86rem; }
.repair-controls select { max-width: 100%; min-height: 42px; padding: 6px; border: 1px solid var(--workspace-control, #8593a4); border-radius: 7px; color: inherit; background: var(--workspace-surface, white); font: inherit; }
.repair-pagination, .repair-actions { display: flex; gap: 10px; flex-wrap: wrap; }
.status-form, .quote-editor { margin: 0 0 16px; padding: 14px; background: var(--workspace-surface, white); border: 1px solid var(--workspace-line, #e0dcd7); border-radius: 8px; }
.status-form h3, .status-form p { margin: 0; }
.status-form .account-primary, .quote-editor .account-primary { min-height: 42px; padding: 8px 14px; border: 1px solid var(--workspace-accent, #a6451b); border-radius: 5px; background: var(--workspace-accent, #a6451b); color: white; font: inherit; cursor: pointer; }
.status-form button:disabled, .quote-editor button:disabled { cursor: not-allowed; opacity: .6; }
.callback, .quote-editor summary { font-weight: 650; }
.quote-editor { margin-top: 16px; }
.quote-editor summary { cursor: pointer; }
.quote-editor .account-form { margin-bottom: 0; }
@media (max-width: 420px) { .repair-controls h2 { flex-basis: 100%; } }
</style>
