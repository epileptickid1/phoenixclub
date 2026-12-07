<script setup>
import { computed, nextTick, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { accountError, customerApi, refreshAccount, safeReturn } from '../account';
const route = useRoute();
const router = useRouter();
const action = ref(['reset', 'verify'].includes(route.query.action) ? route.query.action : 'login');
const email = ref('');
const password = ref('');
const busy = ref(false);
const error = ref(route.query.error ? 'Вхід через провайдера не завершено. Спробуйте ще раз або увійдіть за паролем. Якщо ця пошта вже зареєстрована, використайте наявний обліковий запис.' : '');
const notice = ref('');
const errorSummary = ref(null);
const capabilities = ref({});
const target = computed(() => safeReturn(route.query.next));
onMounted(async () => {
  try { capabilities.value = (await customerApi.get('/account/capabilities')).data; }
  catch (err) { error.value = accountError(err); }
});
const labels = { login: 'Увійти', register: 'Створити обліковий запис', forgot: 'Відновити пароль', reset: 'Зберегти новий пароль', verify: 'Підтвердити пошту' };
function changeAction(value) { action.value = value; error.value = ''; notice.value = ''; password.value = ''; }
async function submit() {
  if (busy.value) return;
  busy.value = true; error.value = ''; notice.value = '';
  try {
    if (action.value === 'verify') {
      await customerApi.post('/account/verify', { token: route.query.token });
      notice.value = 'Пошту підтверджено. Тепер увійдіть.';
      action.value = 'login';
    } else if (action.value === 'forgot') {
      await customerApi.post('/account/forgot-password', { email: email.value });
      notice.value = 'Якщо обліковий запис існує, ви отримаєте лист із посиланням.';
    } else if (action.value === 'reset') {
      await customerApi.post('/account/reset-password', { token: route.query.token, password: password.value });
      password.value = ''; action.value = 'login';
      notice.value = 'Пароль змінено. Увійдіть з новим паролем.';
      await router.replace({ path: '/auth', query: { next: target.value } });
    } else {
      if (action.value === 'register') await customerApi.post('/account/register', { email: email.value, password: password.value });
      await customerApi.post('/account/login', new URLSearchParams({ username: email.value, password: password.value }));
      password.value = '';
      await refreshAccount();
      await router.replace(target.value);
    }
  } catch (err) { error.value = accountError(err); await nextTick(); errorSummary.value?.focus(); }
  finally { busy.value = false; }
}
</script>
<template>
  <section class="account-page auth-page">
    <p class="eyebrow">PHOENIXCLUB / ОБЛІКОВИЙ ЗАПИС</p>
    <h1>{{ labels[action] }}</h1>
    <div class="account-tabs" v-if="['login', 'register'].includes(action)">
      <button :aria-pressed="action === 'login'" @click="changeAction('login')">Вхід</button>
      <button :aria-pressed="action === 'register'" @click="changeAction('register')">Реєстрація</button>
    </div>
    <form @submit.prevent="submit" class="account-form">
      <p v-if="error" ref="errorSummary" tabindex="-1" role="alert" class="account-error">{{ error }}</p>
      <label v-if="!['reset', 'verify'].includes(action)">Електронна пошта<input type="email" v-model="email" autocomplete="email" maxlength="320" required /></label>
      <label v-if="['login', 'register', 'reset'].includes(action)">Пароль<input type="password" v-model="password" :autocomplete="action === 'login' ? 'current-password' : 'new-password'" :minlength="action === 'login' ? 1 : 12" maxlength="128" required /></label>
      <p v-if="['register', 'reset'].includes(action)">Від 12 до 128 символів. Можна використовувати менеджер паролів.</p>
      <p v-if="action === 'register'">Підходить пошта будь-якого провайдера, зокрема Yahoo, Gmail чи iCloud. Підтвердження пошти зараз не обов’язкове для входу.</p>
      <p v-if="notice" role="status">{{ notice }}</p>
      <button class="account-primary" :disabled="busy">{{ busy ? 'Зачекайте…' : labels[action] }}</button>
    </form>
    <template v-if="['login', 'register'].includes(action)">
      <div class="provider-buttons">
        <template v-for="provider in ['google', 'apple']" :key="provider">
          <a v-if="capabilities[provider]" :href="`/api/account/oauth/${provider}/start?next=${encodeURIComponent(target)}`">Увійти через {{ provider === 'google' ? 'Google' : 'Apple' }}</a>
          <button v-else disabled>{{ provider === 'google' ? 'Google' : 'Apple' }} — ще не підключено</button>
        </template>
      </div>
      <button v-if="capabilities.email_delivery" @click="changeAction('forgot')">Забули пароль?</button>
      <p v-else>Відновлення пароля поштою ще не підключено.</p>
    </template>
    <button v-else @click="changeAction('login')">Повернутися до входу</button>
    <router-link to="/category/all">Продовжити покупки</router-link>
  </section>
</template>
