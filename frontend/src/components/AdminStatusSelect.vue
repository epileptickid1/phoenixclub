<script setup>
const props = defineProps({
  status: { type: String, required: true },
  label: { type: String, required: true },
  disabled: Boolean,
});
const emit = defineEmits(['change']);

function choose(event) {
  const requested = event.target.value;
  event.target.value = props.status;
  if (requested !== props.status) emit('change', requested);
}
</script>

<template>
  <select class="admin-status-select" :value="status" :aria-label="label"
    :disabled="disabled" @change="choose">
    <slot />
  </select>
</template>

<style scoped>
.admin-status-select {
  width: 100%;
  min-width: 0;
  min-height: 44px;
  padding: 6px;
  color: var(--workspace-ink, #202027);
  background: var(--workspace-surface, white);
  border: 1px solid var(--workspace-control, #8593a4);
  border-radius: 7px;
  font: inherit;
  font-size: .87rem;
  font-weight: 650;
  cursor: pointer;
}
.admin-status-select:disabled { opacity: 1; cursor: default; background: var(--workspace-canvas, #fbf9f6); }
</style>
