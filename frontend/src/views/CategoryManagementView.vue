<script setup>
import { ref, onMounted } from 'vue';
import api from '../api';
import { categories, categoriesError, loadCategories } from '../catalog';

const name = ref('');
const editingId = ref(null);
const busy = ref(false);
const error = ref('');
const message = ref('');
const pendingDelete = ref(null);
onMounted(loadCategories);
function edit(category) { editingId.value = category.id; name.value = category.name; error.value = ''; }
function reset() { editingId.value = null; name.value = ''; }
async function save() {
  if (busy.value) return;
  busy.value = true; error.value = ''; message.value = '';
  try {
    const payload = { name: name.value.trim() };
    if (editingId.value) await api.put(`/categories/${editingId.value}`, payload);
    else await api.post('/categories', payload);
    reset(); await loadCategories(); message.value = 'Категорію збережено';
  } catch (e) { error.value = e.response?.data?.detail || 'Не вдалося зберегти категорію'; }
  finally { busy.value = false; }
}
async function remove() {
  if (busy.value || !pendingDelete.value) return;
  busy.value = true; error.value = ''; message.value = '';
  try {
    await api.delete(`/categories/${pendingDelete.value.id}`);
    if (editingId.value === pendingDelete.value.id) reset();
    pendingDelete.value = null; await loadCategories(); message.value = 'Категорію видалено';
  } catch (e) { error.value = e.response?.data?.detail || 'Не вдалося видалити категорію'; }
  finally { busy.value = false; }
}
</script>

<template>
  <section class="category-manager">
    <router-link to="/admin">← Адмін-панель</router-link>
    <h1>Категорії</h1>
    <p>Для категорії потрібна лише назва. Категорію з товарами можна видалити після перенесення товарів.</p>
    <form @submit.prevent="save">
      <label for="category-name">{{ editingId ? 'Нова назва категорії' : 'Назва нової категорії' }}</label>
      <input id="category-name" v-model="name" maxlength="100" required :disabled="busy" />
      <button :disabled="busy || !name.trim()">{{ editingId ? 'Зберегти' : 'Додати' }}</button>
      <button v-if="editingId" type="button" @click="reset" :disabled="busy">Скасувати редагування</button>
    </form>
    <p v-if="error || categoriesError" role="alert">{{ error || categoriesError }}</p>
    <p v-if="message" role="status">{{ message }}</p>
    <ul>
      <li v-for="category in categories" :key="category.id">
        <router-link :to="`/category/${category.id}`">{{ category.name }}</router-link>
        <button @click="edit(category)" :disabled="busy">Редагувати</button>
        <button @click="pendingDelete = category" :disabled="busy">Видалити</button>
      </li>
    </ul>
    <div v-if="pendingDelete" class="confirmation" role="group" aria-label="Підтвердження видалення">
      <p>Видалити категорію «{{ pendingDelete.name }}»?</p>
      <button @click="remove" :disabled="busy">Так, видалити</button>
      <button @click="pendingDelete = null" :disabled="busy">Скасувати</button>
    </div>
  </section>
</template>

<style scoped>
.category-manager { max-width: 850px; margin: auto; }
form { display: flex; gap: 12px; flex-wrap: wrap; align-items: center; padding: 20px 0; }
input { padding: 10px; border: 1px solid #333; }
button { padding: 10px 14px; cursor: pointer; }
button:disabled { cursor: default; opacity: .6; }
ul { list-style: none; padding: 0; }
li { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; padding: 12px 0; border-bottom: 1px solid #ddd; }
li a { margin-right: auto; }
.confirmation { border: 2px solid #da6a13; padding: 16px; }
[role=alert] { color: #a21c13; }
button:focus-visible, input:focus-visible { outline: 3px solid #156cc4; outline-offset: 2px; }
</style>
