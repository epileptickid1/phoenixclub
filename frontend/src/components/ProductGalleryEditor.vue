<script setup>
import { computed, onBeforeUnmount, ref, useId, watch } from 'vue';
import api from '../api';

const props = defineProps({
  productId: { type: Number, required: true },
  images: { type: Array, required: true },
  disabled: Boolean,
});
const emit = defineEmits(['update', 'busy-change', 'dirty-change']);

const maxImages = 5;
const maxBytes = 5 * 1024 * 1024;
const fileId = useId();
const mainGroup = useId();
const baseline = ref([]);
const draft = ref([]);
const savedMain = ref(null);
const main = ref(null);
const busy = ref(false);
const conflict = ref(false);
const error = ref('');
const status = ref('');
let nextFileKey = 0;

const dirty = computed(() => draft.value.length !== baseline.value.length
  || main.value !== savedMain.value || draft.value.some(image => image.file));

function releasePreviews() {
  draft.value.forEach(image => {
    if (image.file) URL.revokeObjectURL(image.preview);
  });
}

function useGallery(images) {
  releasePreviews();
  baseline.value = [...images].sort((a, b) => a.id - b.id);
  draft.value = baseline.value.map(image => ({ ...image, key: `saved-${image.id}`, preview: image.image_url }));
  savedMain.value = (draft.value.find(image => image.is_main) || draft.value[0])?.key ?? null;
  main.value = savedMain.value;
}

useGallery(props.images);
watch(dirty, value => emit('dirty-change', value), { immediate: true, flush: 'sync' });
watch(busy, value => emit('busy-change', value), { flush: 'sync' });
onBeforeUnmount(releasePreviews);

function addPhotos(event) {
  const files = Array.from(event.target.files);
  event.target.value = '';
  if (!files.length) return;
  status.value = '';
  error.value = '';
  if (draft.value.length + files.length > maxImages) {
    error.value = `Можна додати ще ${maxImages - draft.value.length} фото.`;
    return;
  }
  if (files.some(file => !/\.(jpe?g|png|webp|gif)$/i.test(file.name) || file.size > maxBytes)) {
    error.value = 'Оберіть файли JPG, PNG, WebP або GIF розміром до 5 МБ кожен.';
    return;
  }
  draft.value.push(...files.map(file => ({ key: `new-${++nextFileKey}`, file, preview: URL.createObjectURL(file) })));
  main.value ??= draft.value[0].key;
}

function removePhoto(index) {
  const [removed] = draft.value.splice(index, 1);
  if (removed.file) URL.revokeObjectURL(removed.preview);
  if (main.value === removed.key) main.value = draft.value[0]?.key ?? null;
  error.value = '';
  status.value = '';
}

async function savePhotos() {
  if (busy.value || props.disabled || conflict.value || !dirty.value) return;
  busy.value = true;
  error.value = '';
  status.value = '';
  const pending = draft.value.filter(image => image.file);
  const body = new FormData();
  const mainImage = draft.value.find(image => image.key === main.value);
  body.append('edit', JSON.stringify({
    expected: baseline.value.map(({ id, is_main }) => ({ id, is_main })),
    keep_ids: draft.value.filter(image => !image.file).map(image => image.id),
    main_image_id: mainImage?.id,
    main_upload_index: mainImage?.file ? pending.indexOf(mainImage) : undefined,
  }));
  pending.forEach(image => body.append('images', image.file));
  try {
    const { data } = await api.put(`/admin/products/${props.productId}/images`, body);
    useGallery(data.images);
    emit('update', data);
    status.value = 'Фотографії збережено.';
  } catch (err) {
    conflict.value = err.response?.status === 409;
    error.value = err.response?.data?.detail || 'Не вдалося зберегти фотографії. Спробуйте ще раз.';
  } finally {
    busy.value = false;
  }
}

async function refreshPhotos() {
  if (busy.value || props.disabled) return;
  busy.value = true;
  error.value = '';
  try {
    const { data } = await api.get(`/products/${props.productId}`);
    useGallery(data.images);
    emit('update', { images: data.images, main_image_url: data.main_image_url });
    conflict.value = false;
    status.value = 'Галерею оновлено.';
  } catch (err) {
    error.value = err.response?.data?.detail || 'Не вдалося оновити галерею. Спробуйте ще раз.';
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <fieldset class="gallery-editor" :disabled="busy || disabled" :aria-busy="busy">
    <legend>Фотографії товару</legend>
    <p v-if="!draft.length">Фотографій ще немає.</p>
    <ul v-else class="gallery-list">
      <li v-for="(image, index) in draft" :key="image.key">
        <img :src="image.preview" alt="">
        <label>
          <input v-model="main" type="radio" :name="mainGroup" :value="image.key" :disabled="conflict"
            :aria-label="`Головне фото ${index + 1}`" @change="status = ''">
          Головне
        </label>
        <button type="button" :disabled="conflict" :aria-label="`Видалити фото ${index + 1}`"
          @click="removePhoto(index)">Видалити</button>
      </li>
    </ul>
    <label :for="fileId">Додати фото</label>
    <input :id="fileId" type="file" multiple accept=".jpg,.jpeg,.png,.webp,.gif"
      :disabled="conflict || draft.length >= maxImages" @change="addPhotos">
    <p class="gallery-hint">До 5 фото по 5 МБ. JPG, PNG, WebP або GIF.</p>
    <p v-if="error" class="gallery-error" role="alert">{{ error }}</p>
    <p v-if="status" role="status">{{ status }}</p>
    <button v-if="conflict" type="button" @click="refreshPhotos">Оновити галерею й скинути зміни фото</button>
    <button v-else type="button" class="save-photos" :disabled="!dirty" @click="savePhotos">
      {{ busy ? 'Збереження фото…' : 'Зберегти фото' }}
    </button>
  </fieldset>
</template>

<style scoped>
.gallery-editor {
  min-width: 0;
  margin: 0;
  border: 1px solid var(--border);
  padding: 12px;
  display: grid;
  gap: 8px;
}
.gallery-editor legend { padding: 0 4px; font-weight: 800; }
.gallery-editor p { margin: 0; }
.gallery-editor > input { max-width: 100%; min-width: 0; }
.gallery-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(110px, 1fr));
  gap: 8px;
  padding: 0;
  margin: 0 0 4px;
  list-style: none;
}
.gallery-list li { display: grid; gap: 4px; padding: 6px; border: 1px solid var(--border); }
.gallery-list img { display: block; width: 100%; aspect-ratio: 1; object-fit: contain; }
.gallery-list label { display: flex; gap: 5px; align-items: center; }
.gallery-editor button {
  min-height: 36px;
  padding: 5px 8px;
  border: 1px solid var(--border);
  background: #fff;
  color: var(--text-main);
  cursor: pointer;
}
.gallery-editor > button { justify-self: start; }
.gallery-editor .save-photos { background: var(--border-dark); color: #fff; font-weight: 700; }
.gallery-editor button:disabled { cursor: default; opacity: .6; }
.gallery-hint { color: var(--text-muted); font-size: .85rem; }
.gallery-error { color: #9b1c1c; }
</style>
