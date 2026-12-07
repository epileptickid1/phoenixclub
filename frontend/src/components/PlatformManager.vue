<script setup>
import { onMounted, ref } from 'vue';
import api from '../api';
import { accountError } from '../account';
import { platforms, platformsError, loadPlatforms } from '../catalog';
const name = ref('');
const editing = ref(null);
const pendingDelete = ref(null);
const busy = ref(false);
const error = ref('');
const notice = ref('');
onMounted(loadPlatforms);
function reset() { editing.value = null; name.value = ''; }
function edit(platform) { editing.value = platform.id; name.value = platform.name; notice.value = ''; }
async function save() {
  if (busy.value) return;
  busy.value = true; error.value = ''; notice.value = '';
  try {
    const body = { name: name.value.trim() };
    if (editing.value) await api.put(`/platforms/${editing.value}`, body);
    else await api.post('/platforms', body);
    reset(); await loadPlatforms(); notice.value = 'Платформу збережено';
  } catch (err) { error.value = accountError(err); }
  finally { busy.value = false; }
}
async function remove() {
  if (busy.value || !pendingDelete.value) return;
  busy.value = true; error.value = ''; notice.value = '';
  try {
    await api.delete(`/platforms/${pendingDelete.value.id}`);
    if (editing.value === pendingDelete.value.id) reset();
    pendingDelete.value = null; await loadPlatforms(); notice.value = 'Платформу видалено';
  } catch (err) { error.value = accountError(err); }
  finally { busy.value = false; }
}
</script>
<template>
  <section class="account-page platform-manager">
    <h2>Платформи</h2>
    <p>Наприклад, PlayStation 5 або Xbox 360. Платформа доступна у формі товару та фільтрах каталогу. Для товарів без прив’язки залиште поле порожнім.</p>
    <form class="account-form" @submit.prevent="save">
      <label>Назва платформи<input v-model="name" maxlength="100" required :disabled="busy" /></label>
      <div class="manager-actions">
        <button class="account-primary" :disabled="busy || !name.trim()">{{ editing ? 'Зберегти платформу' : 'Додати платформу' }}</button>
        <button v-if="editing" type="button" :disabled="busy" @click="reset">Скасувати редагування</button>
      </div>
    </form>
    <p v-if="error || platformsError" role="alert" class="account-error">{{ error || platformsError }}</p>
    <p v-if="notice" role="status">{{ notice }}</p>
    <ul class="platform-list">
      <li v-for="platform in platforms" :key="platform.id">
        <router-link :to="{ path: '/category/all', query: { platform_id: platform.id } }">{{ platform.name }}</router-link>
        <button :disabled="busy" @click="edit(platform)" :aria-label="`Редагувати платформу ${platform.name}`">Редагувати</button>
        <button :disabled="busy" @click="pendingDelete = platform" :aria-label="`Видалити платформу ${platform.name}`">Видалити</button>
      </li>
    </ul>
    <div v-if="pendingDelete" class="delete-confirmation" role="group" aria-label="Підтвердження видалення платформи">
      <p>Видалити «{{ pendingDelete.name }}»? Платформу з товарами спочатку потрібно прибрати або замінити в цих товарах.</p>
      <button :disabled="busy" @click="remove">Так, видалити платформу</button>
      <button :disabled="busy" @click="pendingDelete = null">Скасувати</button>
    </div>
  </section>
</template>
<style scoped>
.platform-manager { max-width: none; margin: 0; }
.platform-list { list-style: none; padding: 0; }
.platform-list li, .manager-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
.platform-list li { padding: 12px 0; border-bottom: 1px solid var(--border); }
.platform-list a { margin-right: auto; font-weight: 700; }
.delete-confirmation { border: 2px solid var(--accent-orange); padding: 16px; margin-top: 20px; }
</style>
