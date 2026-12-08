<script setup>
import { ref } from 'vue';
import { repairLabels } from '../repairs';
import { customerApi, accountError } from '../account';
const props = defineProps({ repair: { type: Object, required: true }, admin: Boolean });
const emit = defineEmits(['updated']);
const error = ref('');
const busy = ref(false);
async function approve() {
  busy.value = true; error.value = '';
  try { await customerApi.post(`/account/repairs/${props.repair.id}/approve`, { revision: props.repair.revision }); emit('updated'); }
  catch (err) { error.value = accountError(err); }
  finally { busy.value = false; }
}
</script>
<template>
  <article class="repair-detail">
    <h2>Ремонт #{{ repair.id }} · {{ repair.device_name }}</h2>
    <p><span class="record-status">{{ repairLabels[repair.status] || `Попередній статус: ${repair.status}` }}</span></p>
    <h3>Несправність</h3><p class="repair-description">{{ repair.issue_description }}</p>
    <p v-if="repair.call_me">Клієнт просить зателефонувати: {{ repair.phone }}</p>
    <div v-if="repair.estimated_cost != null" class="repair-quote"><h3>Пропозиція магазину</h3><strong>{{ Number(repair.estimated_cost).toFixed(2) }} ₴</strong><p>{{ repair.quote_approved ? 'Погоджено клієнтом' : 'Очікується погодження' }}</p></div>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <button v-if="!admin && repair.estimated_cost != null && ['accepted','in_transit_to_center','under_repair'].includes(repair.status) && !repair.quote_approved" :disabled="busy" @click="approve">Погоджую вартість {{ Number(repair.estimated_cost).toFixed(2) }} ₴</button>
    <p v-if="!admin">Погодьте вартість перед відправленням пристрою. Для скасування зв’яжіться з магазином телефоном; інструкції щодо відправлення уточніть у чаті.</p>
    <h3>Історія заявки</h3>
    <ol class="event-timeline">
      <li v-for="event in repair.history" :key="event.id">
        <time>{{ new Date(event.created_at).toLocaleString('uk-UA') }}</time>
        <strong>{{ repairLabels[event.status] || event.status }}</strong>
        <small v-if="admin && event.actor">
          {{ event.actor.startsWith('customer:') ? 'Клієнт' : event.actor.replace(/^admin:/, 'Адміністратор · ') }}
        </small>
        <p>{{ event.note }}</p>
        <span v-if="event.quoted_cost != null">{{ Number(event.quoted_cost).toFixed(2) }} ₴</span>
      </li>
    </ol>
  </article>
</template>
<style scoped>
.repair-detail { overflow-wrap: anywhere; }
.event-timeline small { display: block; color: var(--workspace-muted, #536274); margin-top: 3px; }
.repair-description { white-space: pre-wrap; }
.repair-quote { padding: 20px; background: #fff4eb; margin: 24px 0; }
.repair-quote h3 { margin: 0 0 12px; }
.repair-quote > strong { font-size: 1.5rem; }
.event-timeline { list-style: none; border-left: 2px solid #e76320; padding-left: 20px; margin: 20px 0; }
.event-timeline li { margin: 18px 0; line-height: 1.6; }
.event-timeline strong { display: block; margin: 6px 0; }
time { color: #666; font-size: .85rem; }
</style>
