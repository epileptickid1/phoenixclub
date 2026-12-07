<script setup>
import { computed, onMounted, reactive, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { account, accountError, customerApi, logout, refreshAccount } from '../account';
import StoreChat from '../components/StoreChat.vue';
import MyOrders from '../components/MyOrders.vue';
import RepairsView from './RepairsView.vue';
import { isAdmin } from '../adminSession';
const router = useRouter();
const route = useRoute();
const sections = [['profile','Профіль'],['orders','Мої замовлення'],['repairs','Мої заявки на ремонт'],['chat','Чат із магазином'],['bonuses','Бонуси']];
const tab = computed({ get: () => sections.some(([key]) => key === route.query.section) ? route.query.section : 'profile', set: section => router.push({ path: '/account', query: { section } }) });
const profile = reactive({ first_name: '', last_name: '', phone: '' });
const notice = ref('');
const error = ref('');
const busy = ref(false);
const mail = ref(false);
onMounted(async () => {
  try {
    await refreshAccount();
    for (const key of Object.keys(profile)) profile[key] = account.value?.[key] || '';
    mail.value = (await customerApi.get('/account/capabilities')).data.email_delivery;
  } catch (err) { error.value = accountError(err); }
});
async function run(action) {
  if (busy.value) return;
  busy.value = true; error.value = ''; notice.value = '';
  try { await action(); } catch (err) { error.value = accountError(err); } finally { busy.value = false; }
}
async function save() { account.value = (await customerApi.patch('/account/me', profile)).data; notice.value = 'Профіль збережено.'; }
async function verify() { await customerApi.post('/account/request-verify-token', { email: account.value.email }); notice.value = 'Перевірте вашу пошту.'; }
async function signOut() { if (!window.confirm('Вийти з облікового запису покупця?')) return; await logout(); await router.push('/auth'); }
</script>
<template>
  <section class="account-page customer-dashboard">
    <h1>{{ account?.first_name ? `Вітаємо, ${account.first_name}` : 'Мій кабінет' }}</h1>
    <p v-if="isAdmin" class="session-notice">Ви в кабінеті покупця. Окремо активний доступ до панелі адміністратора; він не змінює права цього покупця.</p>
    <div class="dashboard-layout">
    <nav class="dashboard-menu" aria-label="Особистий кабінет">
      <p class="account-identity">{{ account?.email }}</p>
      <button v-for="[key, label] in sections" :key="key" :aria-pressed="tab === key" @click="tab = key; notice = ''; error = ''">{{ label }}</button>
      <button :disabled="busy" @click="run(signOut)">Вийти</button>
    </nav>
    <div class="dashboard-content">
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <p v-if="notice" role="status">{{ notice }}</p>
    <form v-if="tab === 'profile'" class="account-form" @submit.prevent="run(save)">
      <h2>Особисті дані</h2>
      <p>{{ account?.email }} · {{ account?.is_verified ? 'Пошту підтверджено' : 'Пошту не підтверджено' }}</p>
      <button v-if="mail && !account?.is_verified" type="button" :disabled="busy" @click="run(verify)">Підтвердити пошту</button>
      <label>Ім’я<input v-model="profile.first_name" maxlength="100" autocomplete="given-name" /></label>
      <label>Прізвище<input v-model="profile.last_name" maxlength="100" autocomplete="family-name" /></label>
      <label>Телефон<input v-model="profile.phone" type="tel" maxlength="20" autocomplete="tel" /></label>
      <button class="account-primary" :disabled="busy">Зберегти профіль</button>
    </form>
    <div v-else-if="tab === 'bonuses'" class="bonus-panel"><h2>Мої бонуси</h2><p class="bonus-state">Програма готується до запуску</p><p>Баланс поки недоступний. Коли магазин затвердить правила, тут з’являться ваші бонуси, історія нарахувань і списань.</p><h3>Як це працюватиме</h3><p>Перед запуском ми опублікуємо умови отримання, використання та строк дії бонусів. Наразі бонуси не нараховуються і не використовуються для оплати.</p></div>
    <div v-else-if="tab === 'chat'"><h2>Чат із магазином</h2><StoreChat /></div>
    <RepairsView v-else-if="tab === 'repairs'" embedded />
    <div v-else><h2>Мої замовлення</h2><MyOrders /></div>
    </div>
    </div>
  </section>
</template>
