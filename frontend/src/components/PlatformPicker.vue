<script setup>
import { ref, watch, onBeforeUnmount } from 'vue';
import api from '../api';

const model = defineModel();
const props = defineProps({ id: { type: String, required: true } });
const input = ref(null), text = ref(''), selected = ref(null), options = ref([]);
const open = ref(false), active = ref(-1), notice = ref('');
let timer, request, version = 0;

function cancel() {
  ++version;
  clearTimeout(timer);
  request?.abort();
}
function close() { cancel(); open.value = false; active.value = -1; }
function choose(item) {
  close();
  selected.value = item;
  text.value = item?.name ?? '';
  model.value = item?.id ?? null;
  input.value?.setCustomValidity('');
  notice.value = '';
}
watch(model, async (id, _, cleanup) => {
  if (id === selected.value?.id) return;
  if (id == null) { choose(null); return; }
  close();
  const own = version;
  const controller = new AbortController();
  cleanup(() => controller.abort());
  try {
    const { data } = await api.get('/platforms/' + id, { signal: controller.signal });
    if (!controller.signal.aborted && own === version && model.value === id) choose(data);
  } catch { if (!controller.signal.aborted) notice.value = 'Не вдалося прочитати платформу.'; }
}, { immediate: true });

async function search(all) {
  const own = ++version;
  request = new AbortController();
  try {
    const { data } = await api.get(all ? '/platforms' : '/platforms/suggestions', {
      params: all ? undefined : { q: text.value.trim() }, signal: request.signal,
    });
    if (own !== version) return;
    options.value = data;
    open.value = true;
    notice.value = data.length ? '' : 'Платформ не знайдено.';
  } catch { if (own === version) notice.value = 'Не вдалося завантажити платформи.'; }
}
function type(event) {
  close(); options.value = []; notice.value = '';
  text.value = event.target.value;
  if (!text.value) { choose(null); return; }
  input.value.setCustomValidity(text.value === selected.value?.name ? '' : 'Оберіть платформу зі списку або очистьте поле.');
  if (text.value.trim().length >= 3) timer = setTimeout(() => search(false), 250);
}
function browse() {
  close(); options.value = []; input.value.focus(); search(true);
}
function keydown(event) {
  if (event.key === 'Escape') { choose(selected.value); return; }
  if (!open.value || !options.value.length) return;
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault();
    if (active.value < 0) active.value = event.key === 'ArrowDown' ? 0 : options.value.length - 1;
    else active.value = (active.value + (event.key === 'ArrowDown' ? 1 : -1) + options.value.length) % options.value.length;
    document.getElementById(props.id + '-opt-' + active.value)?.scrollIntoView({ block: 'nearest' });
  } else if (event.key === 'Enter' && active.value >= 0) {
    event.preventDefault(); choose(options.value[active.value]);
  }
}
onBeforeUnmount(cancel);
</script>
<template>
  <div class="picker" @focusout="event => { if (!event.currentTarget.contains(event.relatedTarget)) close(); }">
    <label :for="id">Платформа (необов'язково)</label>
    <div class="picker-input">
      <input :id="id" ref="input" :value="text" role="combobox" aria-autocomplete="list" autocomplete="off"
        :aria-controls="id + '-choices'" :aria-expanded="open"
        :aria-activedescendant="active >= 0 ? id + '-opt-' + active : undefined"
        placeholder="Пошук від 3 символів" maxlength="100" @input="type" @keydown="keydown" />
      <button type="button" @click="browse" aria-label="Показати всі платформи">Усі</button>
    </div>
    <ul :id="id + '-choices'" v-show="open && options.length" role="listbox" aria-label="Платформи">
      <li v-for="(item, index) in options" :key="item.id" :id="id + '-opt-' + index" role="option"
        :aria-selected="index === active" @mousedown.prevent @click="choose(item)">{{ item.name }}</li>
    </ul>
    <small aria-live="polite">{{ notice }}</small>
  </div>
</template>
<style scoped>
.picker { position: relative; min-width: 0; }
label { display: block; font-weight: 600; margin-bottom: 8px; }
.picker-input { display: flex; }
input, button { border: 1px solid #555; padding: 12px; font: inherit; background: white; }
input { width: 100%; min-width: 0; }
button, li { cursor: pointer; }
ul { position: absolute; z-index: 2; width: 100%; max-height: 14rem; overflow: auto; background: white; border: 1px solid #555; list-style: none; padding: 0; margin: 0; }
li { padding: .6rem; }
li:hover, li[aria-selected=true] { background: #ffe3c7; }
</style>
