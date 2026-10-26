<script setup>
import { onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import { account, accountError, customerApi, logout, refreshAccount } from '../account';
import StoreChat from '../components/StoreChat.vue';
import MyOrders from '../components/MyOrders.vue';
const router = useRouter();
const tab = ref('profile');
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
async function signOut() { await logout(); await router.push('/auth'); }
</script>
<template>
  <section class="account-page">
    <p class="eyebrow">PHOENIXCLUB / МІЙ КАБІНЕТ</p>
    <h1>{{ account?.first_name ? `Вітаємо, ${account.first_name}` : 'Мій кабінет' }}</h1>
    <router-link to="/repairs">Мої заявки на ремонт / подати заявку</router-link>
    <nav class="account-tabs" aria-label="Особистий кабінет">
      <button v-for="[key, label] in [['profile','Профіль'],['chat','Чат із магазином'],['bonuses','Бонуси'],['orders','Мої замовлення']]" :key="key" :aria-pressed="tab === key" @click="tab = key">{{ label }}</button>
      <button :disabled="busy" @click="run(signOut)">Вийти</button>
    </nav>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <p v-if="notice" role="status">{{ notice }}</p>
    <form v-if="tab === 'profile'" class="account-form" @submit.prevent="run(save)">
      <p>{{ account?.email }} · {{ account?.is_verified ? 'Пошту підтверджено' : 'Пошту не підтверджено' }}</p>
      <button v-if="mail && !account?.is_verified" type="button" :disabled="busy" @click="run(verify)">Підтвердити пошту</button>
      <label>Ім’я<input v-model="profile.first_name" maxlength="100" autocomplete="given-name" /></label>
      <label>Прізвище<input v-model="profile.last_name" maxlength="100" autocomplete="family-name" /></label>
      <label>Телефон<input v-model="profile.phone" type="tel" maxlength="20" autocomplete="tel" /></label>
      <button class="account-primary" :disabled="busy">Зберегти профіль</button>
    </form>
    <div v-else-if="tab === 'bonuses'"><h2>Бонуси</h2><p>Бонусна програма ще не запущена. Правила нарахування та використання з’являться тут.</p></div>
    <div v-else-if="tab === 'chat'"><h2>Чат із магазином</h2><StoreChat /></div>
    <div v-else><h2>Мої замовлення</h2><MyOrders /></div>
  </section>
</template>
