<script setup>
import { onMounted, reactive, ref } from 'vue';
import { account, customerApi, accountError } from '../account';
import { repairLabels } from '../repairs';
import RepairDetails from '../components/RepairDetails.vue';
const form = reactive({ device_name: '', issue_description: '', phone: account.value?.phone || '', call_me: false });
const repairs = ref([]);
const selected = ref(null);
const error = ref('');
const busy = ref(false);
const offset = ref(0);
async function load() {
  try { repairs.value = (await customerApi.get('/account/repairs', { params: { offset: offset.value } })).data; }
  catch (err) { error.value = accountError(err); }
}
async function select(id) {
  try { selected.value = (await customerApi.get(`/account/repairs/${id}`)).data; }
  catch (err) { error.value = accountError(err); }
}
async function submit() {
  if (busy.value) return;
  busy.value = true; error.value = '';
  try {
    const { data } = await customerApi.post('/account/repairs', form);
    form.device_name = ''; form.issue_description = ''; offset.value = 0;
    await load(); await select(data.id);
  } catch (err) { error.value = accountError(err); }
  finally { busy.value = false; }
}
onMounted(load);
</script>
<template>
  <section class="account-page">
    <p class="eyebrow">PHOENIXCLUB / СЕРВІС</p><h1>Заявка на ремонт</h1>
    <router-link to="/account">Мій кабінет і чат із магазином</router-link>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <form class="account-form" @submit.prevent="submit">
      <label>Назва пристрою<input v-model="form.device_name" maxlength="255" required /></label>
      <label>Опишіть несправність<textarea v-model="form.issue_description" maxlength="5000" rows="4" required /></label>
      <label><span><input style="width:auto" type="checkbox" v-model="form.call_me" /> Зателефонуйте мені — хочу поговорити з експертом</span></label>
      <label>Телефон {{ form.call_me ? '(обов’язково)' : '(необов’язково)' }}<input v-model="form.phone" type="tel" autocomplete="tel" maxlength="20" :required="form.call_me" /></label>
      <button class="account-primary" :disabled="busy">{{ busy ? 'Надсилання…' : 'Надіслати заявку' }}</button>
    </form>
    <h2>Мої заявки</h2>
    <div class="account-tabs"><button v-for="repair in repairs" :key="repair.id" @click="select(repair.id)">#{{ repair.id }} {{ repair.device_name }} · {{ repairLabels[repair.status] || repair.status }}</button></div>
    <div class="account-tabs"><button v-if="offset" @click="offset -= 50; load()">Новіші</button><button v-if="repairs.length === 50" @click="offset += 50; load()">Старіші</button></div>
    <RepairDetails v-if="selected" :repair="selected" @updated="select(selected.id); load()" />
  </section>
</template>
