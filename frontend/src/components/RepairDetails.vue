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
  <article>
    <h2>Ремонт #{{ repair.id }} · {{ repair.device_name }}</h2>
    <p>{{ repairLabels[repair.status] || `Попередній статус: ${repair.status}` }}</p>
    <p class="repair-description">{{ repair.issue_description }}</p>
    <p v-if="repair.call_me">Клієнт просить зателефонувати: {{ repair.phone }}</p>
    <p v-if="repair.estimated_cost != null">Запропонована вартість: <strong>{{ Number(repair.estimated_cost).toFixed(2) }} ₴</strong> · {{ repair.quote_approved ? 'Погоджено клієнтом' : 'Очікується погодження' }}</p>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <button v-if="!admin && ['accepted','in_transit_to_center','under_repair'].includes(repair.status) && !repair.quote_approved" :disabled="busy" @click="approve">Погоджую вартість {{ Number(repair.estimated_cost).toFixed(2) }} ₴</button>
    <p v-if="!admin">Погодьте вартість перед відправленням пристрою. Для скасування зв’яжіться з магазином телефоном; інструкції щодо відправлення уточніть у чаті.</p>
    <h3>Історія заявки</h3>
    <ol><li v-for="event in repair.history" :key="event.id"><time>{{ new Date(event.created_at).toLocaleString('uk-UA') }}</time> — {{ repairLabels[event.status] || event.status }}. {{ event.note }}<span v-if="event.quoted_cost != null"> · {{ Number(event.quoted_cost).toFixed(2) }} ₴</span></li></ol>
  </article>
</template>
<style scoped>.repair-description { white-space: pre-wrap; overflow-wrap: anywhere; } li { margin-bottom: 12px; line-height: 1.5; }</style>
