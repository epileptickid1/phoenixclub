<script setup>
import { ref } from 'vue';
import api from '../api';
import { categories, categoriesError, loadCategories } from '../catalog';

const name = ref('');
const editingId = ref(null);
const busy = ref(false);
const error = ref('');
const message = ref('');
const pendingDelete = ref(null);
const nameInput = ref(null);

function edit(category) {
  editingId.value = category.id;
  name.value = category.name;
  error.value = '';
  message.value = '';
  pendingDelete.value = null;
  nameInput.value?.focus();
}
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
  <section class="category-manager" aria-labelledby="category-manager-title">
    <h2 id="category-manager-title">Категорії</h2>
    <form @submit.prevent="save">
      <label class="category-field" for="category-name">
        {{ editingId ? 'Нова назва категорії' : 'Назва нової категорії' }}
        <input id="category-name" ref="nameInput" v-model="name" maxlength="100" required :disabled="busy" />
      </label>
      <div class="category-actions">
        <button class="primary-action" :disabled="busy || !name.trim()">{{ editingId ? 'Зберегти' : 'Додати' }}</button>
        <button v-if="editingId" type="button" @click="reset" :disabled="busy">Скасувати редагування</button>
      </div>
    </form>
    <p v-if="error || categoriesError" role="alert">{{ error || categoriesError }}</p>
    <p v-if="message" role="status">{{ message }}</p>
    <ul v-if="categories.length">
      <li v-for="category in categories" :key="category.id">
        <div class="category-row">
          <router-link :to="`/category/${category.id}`">{{ category.name }}</router-link>
          <div class="category-actions">
            <button @click="edit(category)" :disabled="busy">Редагувати</button>
            <button @click="pendingDelete = category" :disabled="busy">Видалити</button>
          </div>
        </div>
        <div v-if="pendingDelete?.id === category.id" class="confirmation" role="group" aria-label="Підтвердження видалення">
          <p>Видалити категорію «{{ category.name }}»? Якщо в ній є товари, спочатку перенесіть їх.</p>
          <div class="category-actions">
            <button class="delete-action" @click="remove" :disabled="busy">Так, видалити</button>
            <button @click="pendingDelete = null" :disabled="busy">Скасувати</button>
          </div>
        </div>
      </li>
    </ul>
    <p v-else-if="!categoriesError" class="category-empty">Категорій ще немає.</p>
  </section>
</template>

<style scoped>
.category-manager { min-width: 0; color: var(--workspace-ink, #1c2735); }
h2 { margin: 0 0 16px; font-size: 1.5rem; }
form {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  align-items: flex-end;
  background: var(--workspace-surface, #fff);
  border: 1px solid var(--workspace-line, #dbe2e9);
  border-radius: 12px;
  padding: 16px;
  margin-bottom: 20px;
}
.category-field { display: grid; gap: 6px; flex: 1 1 13rem; min-width: 0; font-weight: 600; }
input, button {
  min-height: 42px;
  border: 1px solid var(--workspace-line, #dbe2e9);
  border-radius: 8px;
  background: var(--workspace-surface, #fff);
  color: inherit;
  padding: 8px 12px;
  font: inherit;
}
input { width: 100%; min-width: 0; box-sizing: border-box; }
button { cursor: pointer; font-weight: 600; }
button:disabled { cursor: default; opacity: .6; }
.primary-action { color: #fff; background: var(--workspace-accent, #ae461b); border-color: transparent; }
.category-actions { display: flex; flex-wrap: wrap; gap: 8px; }
ul {
  list-style: none;
  margin: 0;
  padding: 0;
  border: 1px solid var(--workspace-line, #dbe2e9);
  background: var(--workspace-surface, #fff);
  border-radius: 12px;
}
li { padding: 12px 16px; }
li + li { border-top: 1px solid var(--workspace-line, #dbe2e9); }
.category-row { display: flex; gap: 8px 12px; align-items: center; flex-wrap: wrap; }
.category-row a { color: inherit; flex: 1 1 12rem; font-weight: 650; overflow-wrap: anywhere; }
.confirmation { margin-top: 12px; padding: 12px; border-left: 3px solid #a21c13; background: #fff5f3; }
.confirmation p { margin: 0 0 8px; }
.delete-action, [role=alert] { color: #a21c13; }
.category-empty { color: var(--workspace-muted, #516477); }
button:focus-visible, input:focus-visible, a:focus-visible { outline: 2px solid var(--workspace-accent, #ae461b); outline-offset: 2px; }
</style>
