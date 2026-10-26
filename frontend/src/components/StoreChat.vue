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
  <section aria-label="Чат із магазином">
    <div class="account-tabs"><button @click="load()">Оновити повідомлення</button><button v-if="before" @click="load(true)">Раніші повідомлення</button></div>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <p v-if="!messages.length">Повідомлень поки немає. Напишіть магазину.</p>
    <ol class="chat-messages" aria-live="polite">
      <li v-for="message in messages" :key="message.id" :class="{ store: message.sender === 'store' }">
        <strong>{{ message.sender === 'store' ? 'PHOENIXCLUB' : 'Клієнт' }}</strong>
        <time>{{ new Date(message.created_at).toLocaleString('uk-UA') }}</time>
        <p>{{ message.body }}</p>
      </li>
    </ol>
    <form class="account-form" @submit.prevent="send">
      <label>Повідомлення<textarea v-model="text" rows="3" maxlength="4000" required /></label>
      <button class="account-primary" :disabled="busy || !text.trim()">{{ busy ? 'Надсилання…' : 'Надіслати' }}</button>
    </form>
  </section>
</template>
<style scoped>
.chat-messages { list-style: none; padding: 0; display: grid; gap: 12px; max-height: 480px; overflow-y: auto; }
.chat-messages li { border: 1px solid #ddd; padding: 14px; border-radius: 8px; margin-right: 32px; }
.chat-messages .store { margin-right: 0; margin-left: 32px; background: #fff5ea; }
.chat-messages p { white-space: pre-wrap; overflow-wrap: anywhere; margin-bottom: 0; }
time { display: block; font-size: .8rem; margin-top: 4px; }
</style>
