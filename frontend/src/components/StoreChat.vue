<script setup>
import { ref, watch } from 'vue';
import api from '../api';
import { customerApi, accountError } from '../account';
const props = defineProps({ accountId: { type: String, default: '' } });
const messages = ref([]);
const before = ref(null);
const text = ref('');
const error = ref('');
const busy = ref(false);
const client = () => props.accountId ? api : customerApi;
const path = () => props.accountId ? `/admin/conversations/${props.accountId}` : '/account/chat';
const ownMessage = message => (message.sender === 'store') === Boolean(props.accountId);
function sender(message) {
  if (ownMessage(message)) return 'Ви';
  return message.sender === 'store' ? 'PhoenixClub' : 'Клієнт';
}
let generation = 0;
async function load(older = false) {
  const requestGeneration = ++generation;
  error.value = '';
  try {
    const { data } = await client().get(path(), { params: older ? { before: before.value } : {} });
    if (requestGeneration !== generation) return;
    messages.value = older ? [...data.messages, ...messages.value] : data.messages;
    before.value = data.next_before;
  } catch (err) { if (requestGeneration === generation) error.value = accountError(err); }
}
watch(() => props.accountId, () => { text.value = ''; messages.value = []; load(); }, { immediate: true });
async function send() {
  if (busy.value || !text.value.trim()) return;
  busy.value = true; error.value = '';
  try { await client().post(path(), { body: text.value }); text.value = ''; await load(); }
  catch (err) { error.value = accountError(err); }
  finally { busy.value = false; }
}
</script>
<template>
  <section :aria-label="accountId ? 'Чат із клієнтом' : 'Чат із магазином'">
    <div class="account-tabs chat-actions"><button @click="load()">Оновити повідомлення</button><button v-if="before" @click="load(true)">Раніші повідомлення</button></div>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <p v-if="!messages.length" class="workspace-empty">Повідомлень поки немає.</p>
    <ol v-else class="chat-messages" aria-live="polite">
      <li v-for="message in messages" :key="message.id" :class="{ own: ownMessage(message) }">
        <div class="chat-message-author">
          <strong>{{ sender(message) }}</strong>
          <time :datetime="message.created_at">{{ new Date(message.created_at).toLocaleString('uk-UA') }}</time>
        </div>
        <p>{{ message.body }}</p>
      </li>
    </ol>
    <form class="account-form chat-form" @submit.prevent="send">
      <label>Повідомлення<textarea v-model="text" rows="3" maxlength="4000" required /></label>
      <button class="account-primary" :disabled="busy || !text.trim()">{{ busy ? 'Надсилання…' : 'Надіслати' }}</button>
    </form>
  </section>
</template>
<style scoped>
.chat-messages { list-style: none; padding: 0; display: grid; gap: 12px; max-height: 480px; overflow-y: auto; }
.chat-actions { margin: 0 0 14px; }
.chat-messages li {
  margin-right: clamp(14px, 7vw, 42px);
  padding: 12px 14px;
  border: 1px solid var(--workspace-line, #dbe2e9);
  border-radius: 8px;
  background: #f5f7fa;
}
.chat-messages .own { margin-right: 0; margin-left: clamp(14px, 7vw, 42px); background: #fff1e9; }
.chat-message-author { display: flex; flex-wrap: wrap; align-items: baseline; gap: 3px 12px; }
.chat-messages p { white-space: pre-wrap; overflow-wrap: anywhere; margin: 5px 0 0; }
time { font-size: .8rem; color: var(--workspace-muted, #536274); }
.chat-form { max-width: none; margin: 14px 0 0; gap: 10px; }
.chat-form textarea { resize: vertical; }
.chat-form button { justify-self: end; }
</style>
