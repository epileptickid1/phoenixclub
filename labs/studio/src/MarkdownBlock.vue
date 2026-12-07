<script setup>
import { computed, nextTick, ref } from 'vue'
import InlineMarkdown from './InlineMarkdown.vue'

const props = defineProps({
  block: { type: Object, required: true },
  draft: Object,
  index: { type: Number, required: true },
  selected: Boolean,
  first: Boolean,
  last: Boolean,
  readOnly: Boolean,
})
const emit = defineEmits(['select', 'draft', 'move', 'remove', 'discard', 'resolve', 'drag'])
const formats = { paragraph: 'Абзац', heading: 'Заголовок', bullets: 'Маркований список', numbered: 'Нумерований список', code: 'Код' }
const input = ref(null)
const content = computed(() => props.draft || props.block)
const lines = computed(() => content.value.text.split('\n').map((line) => line.trim()).filter(Boolean))

async function select() {
  const opening = !props.selected
  emit('select', opening)
  if (opening) await nextTick(() => input.value?.focus())
}

function keyboard(event) {
  if (!event.altKey || !['ArrowUp', 'ArrowDown'].includes(event.key)) return
  event.preventDefault()
  emit('move', event.key === 'ArrowUp' ? -1 : 1)
}
</script>

<template>
  <div class="block-head" @keydown="keyboard">
    <button
      class="grip"
      type="button"
      draggable="true"
      :aria-label="`Перетягнути блок ${index + 1} або перемістити його клавішами Alt і стрілка`"
      :disabled="readOnly"
      @dragstart="emit('drag', $event)"
    >⠿</button>
    <span class="block-kind">{{ formats[content.format] }}</span>
    <span v-if="draft && !draft.conflict" class="draft-flag">Чернетка</span>
    <div class="block-actions">
      <button type="button" aria-label="Перемістити вище" :disabled="first || readOnly" @click="emit('move', -1)">↑</button>
      <button type="button" aria-label="Перемістити нижче" :disabled="last || readOnly" @click="emit('move', 1)">↓</button>
      <button type="button" :aria-expanded="selected" @click="select">{{ selected ? 'Готово' : 'Редагувати' }}</button>
    </div>
  </div>
  <div class="block-content">
    <div v-if="selected" class="block-fields">
      <label class="sr-only" :for="`format-${block.id}`">Тип блоку {{ index + 1 }}</label>
      <select :id="`format-${block.id}`" :value="content.format" @change="emit('draft', { format: $event.target.value })">
        <option v-for="(label, format) in formats" :key="format" :value="format">{{ label }}</option>
      </select>
      <label class="sr-only" :for="`text-${block.id}`">Markdown блоку {{ index + 1 }}</label>
      <textarea
        :id="`text-${block.id}`"
        ref="input"
        :value="content.text"
        maxlength="3500"
        rows="3"
        placeholder="Введіть Markdown…"
        @input="emit('draft', { text: $event.target.value })"
        @keydown.esc="emit('select', false)"
      />
      <button type="button" class="quiet danger" :disabled="readOnly || Boolean(draft)" @click="emit('remove')">Видалити блок</button>
    </div>
    <div v-else class="block-preview">
      <p v-if="!content.text" class="empty-line">Порожній блок</p>
      <h3 v-else-if="content.format === 'heading'"><InlineMarkdown :text="content.text" /></h3>
      <component :is="content.format === 'bullets' ? 'ul' : 'ol'" v-else-if="['bullets', 'numbered'].includes(content.format)">
        <li v-for="(line, lineIndex) in lines" :key="lineIndex"><InlineMarkdown :text="line" /></li>
      </component>
      <pre v-else-if="content.format === 'code'"><code>{{ content.text }}</code></pre>
      <p v-else><InlineMarkdown :text="content.text" /></p>
    </div>
    <div v-if="draft?.conflict" class="conflict" role="status">
      <p>Інший учасник змінив цей блок. Обидва варіанти збережено.</p>
      <details><summary>Поточний Markdown на сервері</summary><pre>{{ block.text }}</pre></details>
      <div class="conflict-actions">
        <button type="button" :disabled="readOnly" @click="emit('resolve')">Зберегти мою чернетку</button>
        <button type="button" @click="emit('discard')">Прийняти версію сервера</button>
      </div>
    </div>
  </div>
</template>
