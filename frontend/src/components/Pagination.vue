<script setup>
defineProps({ page: Number, total: Number, pageSize: { type: Number, default: 20 }, busy: Boolean });
defineEmits(['change']);
</script>

<template>
  <nav v-if="total > pageSize" class="pagination" aria-label="Сторінки списку" :aria-busy="busy">
    <button :disabled="busy || page <= 1" @click="$emit('change', page - 1)">Назад</button>
    <span aria-live="polite">{{ page }} / {{ Math.max(1, Math.ceil(total / pageSize)) }}</span>
    <button :disabled="busy || page * pageSize >= total" @click="$emit('change', page + 1)">Далі</button>
  </nav>
</template>

<style scoped>
.pagination { display: flex; align-items: center; justify-content: center; gap: 16px; margin: 24px 0; }
button { min-height: 44px; padding: 8px 20px; cursor: pointer; color: var(--text-main); background: var(--bg-card); border: 1px solid var(--border); border-radius: 6px; }
button:disabled { opacity: .5; cursor: default; }
button:focus-visible { outline: 2px solid var(--accent-orange); outline-offset: 3px; }
</style>
