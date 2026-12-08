<script setup>
import { useId } from 'vue';

defineProps({
  expanded: Boolean,
  disabled: Boolean,
});
defineEmits(['toggle']);
const detailId = useId();
</script>

<template>
  <li class="account-record" :class="{ expanded }">
    <button
      type="button"
      class="account-record-toggle"
      :aria-expanded="expanded"
      :aria-controls="expanded ? detailId : undefined"
      :disabled="disabled"
      @click="$emit('toggle')"
    >
      <span class="account-record-summary"><slot name="summary" /></span>
      <span class="account-record-value"><slot name="value" /></span>
      <span class="account-record-chevron" aria-hidden="true"></span>
    </button>
    <div v-if="expanded" :id="detailId" class="account-record-detail">
      <slot />
    </div>
  </li>
</template>

<style scoped>
.account-record {
  min-width: 0;
  border: 1px solid var(--workspace-line, #dbe2e9);
  border-radius: 10px;
  background: var(--workspace-surface, #fff);
}
.account-record button.account-record-toggle {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto 12px;
  align-items: center;
  gap: 14px;
  width: 100%;
  min-height: 68px;
  padding: 12px 16px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--workspace-ink, #1c2735);
  text-align: left;
}
.account-record button.account-record-toggle:hover,
.account-record.expanded > button.account-record-toggle { background: #f5f7fa; }
.account-record-summary, .account-record-value {
  min-width: 0;
  overflow-wrap: anywhere;
}
.account-record-summary :deep(small) { display: block; margin-top: 4px; color: var(--workspace-muted, #586677); }
.account-record-chevron {
  width: 7px;
  height: 7px;
  border-right: 2px solid var(--workspace-muted, #586677);
  border-bottom: 2px solid var(--workspace-muted, #586677);
  transform: rotate(45deg);
}
.expanded .account-record-chevron { transform: rotate(225deg); }
.account-record-detail {
  padding: clamp(14px, 4vw, 22px);
  border-top: 1px solid var(--workspace-line, #dbe2e9);
  overflow-wrap: anywhere;
}
@media (max-width: 480px) {
  .account-record button.account-record-toggle { gap: 8px; padding-inline: 12px; }
  .account-record-value { max-width: 8rem; text-align: right; }
}
</style>
