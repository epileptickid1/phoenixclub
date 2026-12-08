<script setup>
import { computed, onMounted, reactive, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { account, accountError, customerApi, logout, refreshAccount } from '../account';
import { isAdmin } from '../adminSession';
import StoreChat from '../components/StoreChat.vue';
import MyOrders from '../components/MyOrders.vue';
import RepairsView from './RepairsView.vue';

const router = useRouter();
const route = useRoute();
const sections = [
  ['profile', 'Профіль'],
  ['orders', 'Мої замовлення'],
  ['repairs', 'Мої заявки на ремонт'],
  ['chat', 'Чат із магазином'],
  ['bonuses', 'Бонуси'],
];
const currentSection = computed(() => sections.some(([key]) => key === route.query.section) ? route.query.section : 'profile');
const customerName = computed(() => [account.value?.first_name, account.value?.last_name].filter(Boolean).join(' '));
const initials = computed(() => [account.value?.first_name, account.value?.last_name].filter(Boolean).map(name => name[0]).join('')
  || account.value?.email?.[0] || '');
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
  } catch (err) {
    error.value = accountError(err);
  }
});

function openSection(section) {
  notice.value = '';
  error.value = '';
  router.push({ path: '/account', query: { section } });
}

async function run(action) {
  if (busy.value) return;
  busy.value = true;
  notice.value = '';
  error.value = '';
  try {
    await action();
  } catch (err) {
    error.value = accountError(err);
  } finally {
    busy.value = false;
  }
}

async function save() {
  account.value = (await customerApi.patch('/account/me', profile)).data;
  notice.value = 'Профіль збережено.';
}

async function verify() {
  await customerApi.post('/account/request-verify-token', { email: account.value.email });
  notice.value = 'Перевірте вашу пошту.';
}

async function signOut() {
  if (!window.confirm('Вийти з облікового запису покупця?')) return;
  await logout();
  await router.push('/auth');
}
</script>

<template>
  <section class="workspace customer-workspace">
    <header class="workspace-header"><h1>Мій кабінет</h1></header>
    <div class="workspace-layout">
      <aside class="workspace-sidebar">
        <div class="customer-identity" v-if="account">
          <span class="customer-initials" aria-hidden="true">{{ initials }}</span>
          <div>
            <strong v-if="customerName">{{ customerName }}</strong>
            <span>{{ account.email }}</span>
          </div>
        </div>
        <nav class="workspace-nav" aria-label="Особистий кабінет">
          <button
            v-for="[key, label] in sections"
            :key="key"
            type="button"
            :aria-current="currentSection === key ? 'page' : undefined"
            @click="openSection(key)"
          >{{ label }}</button>
        </nav>
        <div class="customer-session">
          <button type="button" class="customer-logout" :disabled="busy" @click="run(signOut)">Вийти</button>
          <p v-if="isAdmin" class="customer-session-note">Сеанси покупця й адміністратора відкриті окремо.</p>
        </div>
      </aside>

      <div class="workspace-content">
        <p v-if="error" role="alert" class="account-error">{{ error }}</p>
        <p v-if="notice" class="customer-notice" role="status">{{ notice }}</p>
        <section v-if="currentSection === 'profile'">
          <h2>Особисті дані</h2>
          <div class="profile-email">
            <div>
              <span>Електронна пошта</span>
              <strong>{{ account?.email }}</strong>
            </div>
            <span class="profile-mail-status" :class="{ verified: account?.is_verified }">
              {{ account?.is_verified ? 'Пошту підтверджено' : 'Пошту не підтверджено' }}
            </span>
            <button v-if="mail && !account?.is_verified" type="button" :disabled="busy" @click="run(verify)">Підтвердити пошту</button>
          </div>
          <form class="account-form profile-form" @submit.prevent="run(save)">
            <div class="profile-name">
              <label>Ім’я<input v-model="profile.first_name" maxlength="100" autocomplete="given-name" /></label>
              <label>Прізвище<input v-model="profile.last_name" maxlength="100" autocomplete="family-name" /></label>
            </div>
            <label>Телефон<input v-model="profile.phone" type="tel" maxlength="20" autocomplete="tel" /></label>
            <button class="account-primary" :disabled="busy">Зберегти профіль</button>
          </form>
        </section>
        <section v-else-if="currentSection === 'bonuses'">
          <h2>Мої бонуси</h2>
          <p class="workspace-empty">Бонусна програма ще не працює. Після запуску тут з’являться баланс та історія операцій.</p>
        </section>
        <section v-else-if="currentSection === 'chat'">
          <h2>Чат із магазином</h2>
          <StoreChat />
        </section>
        <RepairsView v-else-if="currentSection === 'repairs'" embedded />
        <section v-else>
          <h2>Мої замовлення</h2>
          <MyOrders />
        </section>
      </div>
    </div>
  </section>
</template>

<style scoped>
.customer-identity {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
  padding: 12px 8px 16px;
  border-bottom: 1px solid var(--workspace-line, #dbe2e9);
}
.customer-identity div { min-width: 0; overflow-wrap: anywhere; }
.customer-identity strong { display: block; }
.customer-identity div > span { color: var(--workspace-muted, #586677); font-size: .86rem; }
.customer-initials {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  flex: none;
  border-radius: 8px;
  background: #fbefe8;
  color: var(--workspace-accent, #ae461b);
  font-weight: 750;
  text-transform: uppercase;
}
.customer-session {
  display: flex;
  align-items: flex-start;
  flex-direction: column;
  gap: 10px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--workspace-line, #dbe2e9);
}
.customer-logout { width: 100%; text-align: left; }
.customer-session-note { margin: 0; font-size: .8rem; color: var(--workspace-muted, #536274); }
.customer-workspace .workspace-content {
  padding: clamp(16px, 3vw, 28px);
  border: 1px solid var(--workspace-line, #dbe2e9);
  border-radius: 8px;
  background: var(--workspace-surface, #fff);
}
.workspace-content h2 { margin: 0 0 14px; font-size: 1.28rem; }
.profile-email {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px 18px;
  padding: 16px;
  margin-top: 16px;
  border: 1px solid var(--workspace-line, #dbe2e9);
  border-radius: 8px;
  background: #f5f7fa;
  overflow-wrap: anywhere;
}
.profile-email > div { min-width: 0; margin-right: auto; }
.profile-email > div span {
  display: block;
  margin-bottom: 3px;
  font-size: .85rem;
  color: var(--workspace-muted, #586677);
}
.profile-mail-status { padding: 5px 9px; border-radius: 6px; background: #fff2e4; color: #784612; font-size: .83rem; }
.profile-mail-status.verified { background: #e8f4ed; color: #275a3c; }
.profile-form { max-width: 620px; }
.profile-name { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.profile-form .account-primary { justify-self: start; }
.customer-notice { color: #275a3c; }
@media (max-width: 560px) {
  .profile-name { grid-template-columns: 1fr; }
}
</style>
