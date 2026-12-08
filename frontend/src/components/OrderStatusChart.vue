<script setup>
import { computed, ref, useId, watch } from 'vue';
import api from '../api';

const props = defineProps({ statusRevision: { type: Number, required: true } });
const titleId = useId();
const formatter = new Intl.NumberFormat('uk-UA');
const summary = ref(null);
const loadFailed = ref(false);
const retryCount = ref(0);
const largestCount = computed(() => Math.max(1, ...(summary.value?.by_status ?? []).map(row => row.count)));

watch([() => props.statusRevision, retryCount], async (_, __, onCleanup) => {
  const controller = new AbortController();
  const { signal } = controller;
  onCleanup(() => controller.abort());
  summary.value = null;
  loadFailed.value = false;
  try {
    const { data } = await api.get('/admin/order-status-summary', { signal });
    if (!signal.aborted) summary.value = data;
  } catch {
    if (!signal.aborted) loadFailed.value = true;
  }
}, { immediate: true });
</script>

<template>
  <section class="status-chart" :aria-labelledby="titleId">
    <header class="chart-header">
      <h2 :id="titleId">Замовлення за статусом виконання</h2>
      <p v-if="summary" class="chart-total">
        Усього за весь час <strong>{{ formatter.format(summary.total) }}</strong>
      </p>
    </header>

    <div v-if="loadFailed" class="chart-error">
      <p role="alert">Не вдалося завантажити статистику замовлень.</p>
      <button type="button" @click="retryCount++">Спробувати ще раз</button>
    </div>
    <p v-else-if="!summary" role="status">Завантажуємо статистику замовлень…</p>
    <p v-else-if="summary.total === 0" role="status">Поки немає замовлень.</p>
    <dl
      v-else
      class="chart-values"
      :style="{ '--count-width': Math.max(4, formatter.format(largestCount).length) + 'ch' }"
    >
      <div v-for="{ status, count } in summary.by_status" :key="status" class="chart-row">
        <dt>{{ status }}</dt>
        <dd>
          <span class="bar-track" aria-hidden="true">
            <span class="bar-fill" :style="{ width: (count / largestCount * 100) + '%' }"></span>
          </span>
          <span class="status-count">{{ formatter.format(count) }}</span>
        </dd>
      </div>
    </dl>
  </section>
</template>

<style scoped>
.status-chart {
  margin-block-end: 1.5rem;
  padding: clamp(.875rem, 3vw, 1.5rem);
  border: 1px solid var(--workspace-line, var(--border));
  background: var(--workspace-surface, var(--bg-card));
  border-radius: 8px !important;
  line-height: 1.5;
}

.chart-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: .5rem 1.5rem;
  margin-block-end: 1rem;
}

.chart-header h2 {
  font-size: 1.125rem;
  line-height: 1.35;
  font-weight: 690;
}

.chart-total {
  color: var(--workspace-muted, var(--text-muted));
  font-size: .875rem;
}

.chart-total strong {
  margin-inline-start: .375rem;
  color: var(--text-main);
}

.chart-values {
  display: grid;
  gap: .5rem;
}

.chart-row {
  display: grid;
  grid-template-columns: minmax(0, 8.25rem) minmax(0, 1fr);
  align-items: center;
  gap: .5rem;
  font-size: .875rem;
}

.chart-row dt {
  text-transform: capitalize;
  font-weight: 600;
}

.chart-row dd {
  display: flex;
  align-items: center;
  gap: .625rem;
}

.bar-track {
  flex: 1 1 auto;
  height: .625rem;
  background: var(--border);
}

.bar-fill {
  display: block;
  height: 100%;
  background: var(--workspace-accent, var(--border-dark));
}

.status-count {
  flex: none;
  width: var(--count-width);
  text-align: end;
  font-variant-numeric: tabular-nums;
}

.chart-error button {
  margin-block-start: .75rem;
  min-height: 44px;
  padding: .5rem .875rem;
  border: 1px solid var(--border-dark);
  background: var(--bg-card);
  color: var(--text-main);
  cursor: pointer;
}

.chart-error button:focus-visible {
  outline: 2px solid var(--border-dark);
  outline-offset: 3px;
}
</style>
