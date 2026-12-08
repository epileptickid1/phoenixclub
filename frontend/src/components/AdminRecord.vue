<script setup>
import { useId } from 'vue';

defineProps({
  title: { type: String, required: true },
  date: String,
  customer: String,
  expanded: Boolean,
  amountLabel: { type: String, required: true },
});
defineEmits(['toggle']);
const detailsId = useId();
</script>

<template>
  <li class="admin-record" :class="{ 'admin-record-open': expanded }">
    <div class="admin-record-summary">
      <div class="admin-record-identity">
        <button type="button" class="admin-record-toggle" :aria-expanded="expanded"
          :aria-controls="detailsId" @click="$emit('toggle')">
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
            <path d="m6 4 4 4-4 4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
          <span>{{ title }}</span>
        </button>
        <small v-if="date">{{ new Date(date).toLocaleDateString('uk-UA') }}</small>
      </div>
      <div class="admin-record-customer">
        <strong>{{ customer || 'Не вказано' }}</strong>
        <slot name="contact" />
      </div>
      <div class="admin-record-amount">
        <small>{{ amountLabel }}</small>
        <slot name="amount" />
      </div>
      <div class="admin-record-status"><slot name="status" /></div>
    </div>
    <div :id="detailsId" v-show="expanded" class="admin-record-details">
      <slot v-if="expanded" />
    </div>
    <slot name="feedback" />
  </li>
</template>

<style scoped>
.admin-record {
  min-width: 0;
  list-style: none;
  color: var(--workspace-ink, #202027);
  background: var(--workspace-surface, white);
  border: 1px solid var(--workspace-line, #e0dcd7);
  border-radius: 10px;
  overflow-wrap: anywhere;
}
.admin-record-open { border-color: var(--workspace-accent, #a6451b); }
.admin-record-summary {
  display: grid;
  grid-template-columns: minmax(8rem, 1.15fr) minmax(8rem, 1fr) minmax(7rem, .72fr) minmax(9rem, 1fr);
  gap: 12px 16px;
  align-items: start;
  padding: 14px 16px;
}
.admin-record-summary > div { min-width: 0; }
.admin-record-toggle {
  display: flex;
  gap: 6px;
  align-items: center;
  min-height: 44px;
  margin: -9px 0 -2px -5px;
  padding: 6px 5px;
  background: transparent;
  border: none;
  border-radius: 5px;
  color: inherit;
  font: inherit;
  font-weight: 700;
  text-align: left;
  cursor: pointer;
}
.admin-record-toggle:hover { color: var(--workspace-accent, #a6451b); }
.admin-record-toggle svg { flex: none; }
.admin-record-toggle[aria-expanded=true] svg { transform: rotate(90deg); }
.admin-record-identity small { display: block; margin-left: 22px; }
.admin-record-summary :deep(small) {
  display: block;
  color: var(--workspace-muted, #666);
  font-size: .78rem;
  line-height: 1.45;
}
.admin-record-amount small:first-child { margin-bottom: 2px; }
.admin-record-details {
  padding: clamp(14px, 3vw, 24px);
  border-top: 1px solid var(--workspace-line, #e0dcd7);
  background: var(--workspace-canvas, #fbf9f6);
  border-radius: 0 0 10px 10px;
}
.admin-record-details :deep(article > h2) { margin: 0 0 .75rem; font-size: 1.2rem; }
.admin-record-details :deep(article h3) { font-size: 1rem; }
.admin-record :deep(.admin-record-feedback) { padding: 0 16px 12px; }
@media (max-width: 1060px) {
  .admin-record-summary { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 355px) {
  .admin-record-summary { grid-template-columns: minmax(0, 1fr); }
}
</style>
