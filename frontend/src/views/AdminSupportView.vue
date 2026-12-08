<script setup>
import { ref, watch } from 'vue';
import api from '../api';
import { accountError } from '../account';
import AdminRepairs from '../components/AdminRepairs.vue';
import StoreChat from '../components/StoreChat.vue';

const props = defineProps({ embedded: Boolean, mode: { type: String, default: 'all' } });
const customers = ref([]);
const conversation = ref('');
const offset = ref(0);
const reload = ref(0);
const loading = ref(false);
const error = ref('');

watch([() => props.mode, offset, reload], async (_, __, onCleanup) => {
  if (props.mode === 'repairs') return;
  const controller = new AbortController();
  const { signal } = controller;
  onCleanup(() => controller.abort());
  loading.value = true;
  error.value = '';
  try {
    const { data } = await api.get('/admin/conversations', { params: { offset: offset.value }, signal });
    if (!signal.aborted) customers.value = data;
  } catch (err) {
    if (!signal.aborted) error.value = accountError(err);
  } finally {
    if (!signal.aborted) loading.value = false;
  }
}, { immediate: true });
</script>

<template>
  <section :class="{ 'workspace account-page': !embedded }">
    <template v-if="!embedded">
      <router-link to="/admin?tab=repairs">← Керування магазином</router-link>
      <h1>Ремонт і чат із клієнтами</h1>
    </template>
    <AdminRepairs v-if="mode !== 'chat'" />
    <section v-if="mode !== 'repairs'" class="admin-conversations">
      <header class="conversation-heading">
        <h2>Розмови з клієнтами</h2>
        <button type="button" class="workspace-secondary" :disabled="loading" @click="reload++">Оновити</button>
      </header>
      <p v-if="error" role="alert" class="account-error">{{ error }}</p>
      <p v-if="loading && !customers.length" role="status">Завантажуємо розмови…</p>
      <p v-else-if="!customers.length && !error" class="empty-account">Розмов поки немає.</p>
      <div class="conversation-layout">
        <ul v-if="customers.length" role="list" class="conversation-list">
          <li v-for="customer in customers" :key="customer.account_id">
            <button type="button" class="workspace-secondary" :aria-pressed="conversation === customer.account_id"
              @click="conversation = customer.account_id">{{ customer.name || customer.email }}</button>
          </li>
        </ul>
        <StoreChat v-if="conversation" :key="conversation" :account-id="conversation" />
      </div>
      <nav v-if="offset || customers.length === 50" class="conversation-pagination" aria-label="Сторінки розмов">
        <button v-if="offset" type="button" class="workspace-secondary" :disabled="loading" @click="offset -= 50">Попередні</button>
        <button v-if="customers.length === 50" type="button" class="workspace-secondary" :disabled="loading" @click="offset += 50">Наступні</button>
      </nav>
    </section>
  </section>
</template>

<style scoped>
.admin-conversations { min-width: 0; }
.admin-records + .admin-conversations { margin-top: 28px; }
.conversation-heading, .conversation-pagination { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.conversation-heading { justify-content: space-between; margin-bottom: 16px; }
.conversation-heading h2 { margin: 0; font-size: 1.18rem; }
.conversation-layout { display: grid; grid-template-columns: minmax(170px, .6fr) minmax(0, 1.4fr); gap: 12px; align-items: start; }
.conversation-list { list-style: none; padding: 0; margin: 0; display: grid; gap: 5px; }
.conversation-list button { width: 100%; text-align: left; overflow-wrap: anywhere; }
.conversation-list button[aria-pressed=true] { border-color: var(--workspace-accent, #a6451b); }
.conversation-pagination { margin-top: 14px; }
@media (max-width: 680px) { .conversation-layout { grid-template-columns: minmax(0, 1fr); } }
</style>
