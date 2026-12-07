<script setup>
import { ref, watch } from 'vue';
import api from '../api';
import { accountError } from '../account';
const props = defineProps({ ids: { type: Array, required: true } });
const emit = defineEmits(['applied', 'clear']);
const percent = ref(''), estimate = ref(null), error = ref(''), pending = ref(false);
let generation = 0;
watch([() => [...props.ids], percent], () => { generation++; estimate.value = null; error.value = ''; }, { flush: 'sync' });
const format = new Intl.NumberFormat('uk-UA', { style: 'currency', currency: 'UAH' });
function show(pair) { return pair.filter(x => x !== null).map(x => format.format(Number(x))).join(' / '); }
async function preview() {
  if (pending.value) return;
  pending.value = true; error.value = ''; estimate.value = null;
  const current = generation;
  try {
    const { data } = await api.post('/admin/prices/preview', { ids: props.ids, percent: percent.value });
    if (current === generation) estimate.value = data;
  } catch (e) { error.value = accountError(e); }
  finally { pending.value = false; }
}
async function apply() {
  if (!estimate.value || pending.value) return;
  pending.value = true; error.value = '';
  try {
    const { data } = await api.post('/admin/prices/apply', { preview: estimate.value.preview });
    emit('applied', data.count);
  } catch (e) { error.value = accountError(e); if (e.response?.status === 409) estimate.value = null; }
  finally { pending.value = false; }
}
</script>
<template>
  <section class="bulk" aria-label="Масова зміна цін">
    <h3>Зміна цін · обрано {{ ids.length }}</h3>
    <form @submit.prevent="preview"><label>Зміна, % <input v-model="percent" type="number" min="-100" step=".01" required :disabled="pending"></label>
      <button :disabled="pending">Переглянути нові ціни</button>
      <button type="button" :disabled="pending" @click="emit('clear')">Очистити вибір</button>
    </form>
    <p>Відсоток застосовується до звичайної та наявної акційної ціни. Для зниження введіть від’ємне число.</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <template v-if="estimate">
      <table><thead><tr><th>Товар</th><th>Зараз</th><th>Після зміни</th></tr></thead>
        <tbody><tr v-for="item in estimate.items" :key="item.id"><th scope="row">{{ item.name }}</th><td>{{ show(item.before) }}</td><td>{{ show(item.after) }}</td></tr></tbody>
      </table>
      <button type="button" :disabled="pending" @click="apply">Підтвердити зміну цін</button>
    </template>
  </section>
</template>
<style scoped>
.bulk{padding:1rem;border:1px solid var(--border);margin-bottom:1rem}.bulk h3{margin-top:0}
form{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap}input,button{font:inherit;padding:.45rem}input{width:7em}
th,td{text-align:left;padding:.3rem .5rem;overflow-wrap:anywhere}table{width:100%;margin:1rem 0}p{font-size:.9rem}
</style>
