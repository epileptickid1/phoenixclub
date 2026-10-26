<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { account, customerApi, accountError } from '../account';
import { cartItems, consumePurchased } from '../cart';
import { checkoutKey } from '../checkout';
const router = useRouter();
const draftKey = `checkout_draft_${account.value.id}`;
const pendingKey = `checkout_pending_${account.value.id}`;
const step = ref(1); const busy = ref(false); const error = ref(''); const options = ref(null); const quote = ref(null); const success = ref(null); const pending = ref(null);
const reviewedPayload = ref(null);
const form = reactive({ first_name: account.value.first_name, last_name: account.value.last_name,
  phone: account.value.phone, email: account.value.email, delivery_method: '', delivery_city: '', delivery_destination: '', payment_method: '' });
try { Object.assign(form, JSON.parse(sessionStorage.getItem(draftKey) || '{}')); pending.value = JSON.parse(sessionStorage.getItem(pendingKey) || 'null'); } catch { /* keep defaults */ }
watch(form, () => sessionStorage.setItem(draftKey, JSON.stringify(form)), { deep: true });
const method = computed(() => options.value?.delivery.find((item) => item.code === form.delivery_method));
const payment = computed(() => options.value?.payment.find((item) => item.code === form.payment_method));
const payload = () => ({ ...form, options_revision: options.value.revision, items: cartItems.value.map((item) => ({ product_id: item.id, quantity: item.quantity })) });
onMounted(async () => {
  try { options.value = (await customerApi.get('/checkout/options')).data; }
  catch (err) { error.value = accountError(err); }
});
async function review() {
  if (busy.value) return;
  busy.value = true; error.value = '';
  try { reviewedPayload.value = payload(); quote.value = (await customerApi.post('/checkout/quote', reviewedPayload.value)).data; step.value = 4; }
  catch (err) { error.value = accountError(err); }
  finally { busy.value = false; }
}
async function submit() {
  if (busy.value) return;
  busy.value = true; error.value = '';
  try {
    if (!pending.value) {
      const body = { ...reviewedPayload.value, expected_total: quote.value.total_amount };
      pending.value = { body, key: await checkoutKey({ account_id: account.value.id, ...body }) };
      sessionStorage.setItem(pendingKey, JSON.stringify(pending.value));
    }
    const attempt = pending.value;
    const { data } = await customerApi.post('/orders', attempt.body, { headers: { 'Idempotency-Key': attempt.key } });
    consumePurchased(attempt.body.items, data.order_id);
    success.value = data;
    pending.value = null; sessionStorage.removeItem(pendingKey); sessionStorage.removeItem(draftKey); sessionStorage.removeItem('checkout_attempt');
  } catch (err) {
    error.value = accountError(err);
    if (err.response?.status === 401) { await router.push('/auth?next=/checkout'); return; }
    if (err.response?.status >= 400 && err.response.status < 500) {
      pending.value = null; sessionStorage.removeItem(pendingKey); quote.value = null; step.value = 3;
    }
  } finally { busy.value = false; }
}
</script>
<template>
  <section class="account-page">
    <p class="eyebrow">PHOENIXCLUB / ОФОРМЛЕННЯ</p><h1>Ваше замовлення</h1>
    <p v-if="error" class="account-error" role="alert">{{ error }}</p>
    <div v-if="success" role="status"><h2>Замовлення #{{ success.order_id }} створено</h2><p>Сума: {{ Number(success.total_amount).toFixed(2) }} ₴. Статус оплати відображається окремо в кабінеті.</p><router-link to="/account">Мої замовлення</router-link></div>
    <div v-else-if="pending"><p>Очікуємо підтвердження попередньої спроби. Повторна перевірка використає той самий номер запиту та не створить друге замовлення.</p><button :disabled="busy" @click="submit">Перевірити результат</button></div>
    <p v-else-if="!cartItems.length">Кошик порожній. <router-link to="/category/all">Перейти до каталогу</router-link></p>
    <template v-else>
      <ol class="checkout-steps"><li :aria-current="step === 1 ? 'step' : undefined">Контакти</li><li :aria-current="step === 2 ? 'step' : undefined">Доставка</li><li :aria-current="step === 3 ? 'step' : undefined">Оплата</li><li :aria-current="step === 4 ? 'step' : undefined">Перевірка</li></ol>
      <form v-if="step === 1" class="account-form" @submit.prevent="step = 2">
        <h2>Контакти одержувача</h2><p>Ці дані збережуться в замовленні. Ваш профіль залишиться окремим.</p>
        <label>Ім’я<input v-model="form.first_name" maxlength="100" autocomplete="given-name" required /></label>
        <label>Прізвище<input v-model="form.last_name" maxlength="100" autocomplete="family-name" required /></label>
        <label>Телефон<input v-model="form.phone" type="tel" maxlength="30" autocomplete="tel" required /></label>
        <label>Електронна пошта<input v-model="form.email" type="email" maxlength="255" autocomplete="email" required /></label>
        <button class="account-primary">Перейти до доставки</button>
      </form>
      <form v-if="step === 2" class="account-form" @submit.prevent="step = 3">
        <h2>Доставка Новою поштою</h2>
        <p v-if="!options?.delivery.length" role="status">Магазин ще налаштовує вартість доставки кур’єром, у відділення та поштомат. Оформлення поки недоступне. Ваш кошик збережено.</p>
        <template v-else>
          <label>Спосіб доставки<select v-model="form.delivery_method" required><option value="" disabled>Оберіть спосіб</option><option v-for="item in options.delivery" :key="item.code" :value="item.code">{{ item.label }} · {{ Number(item.fee).toFixed(2) }} ₴</option></select></label>
          <label>Населений пункт<input v-model="form.delivery_city" maxlength="100" required /></label>
          <label>{{ method?.kind === 'courier' ? 'Вулиця, будинок, квартира' : 'Номер і адреса відділення / поштомата' }}<input v-model="form.delivery_destination" maxlength="500" required /></label>
          <p>Доставку оплачуєте магазину разом із замовленням.</p>
        </template>
        <button type="button" @click="step = 1">Назад</button><button class="account-primary" :disabled="!options?.delivery.length">Перейти до оплати</button>
      </form>
      <form v-if="step === 3" class="account-form" @submit.prevent="review">
        <h2>Спосіб оплати</h2><p v-if="!options?.payment.length">Магазин ще не підключив спосіб оплати.</p>
        <label v-else>Оплата<select v-model="form.payment_method" required><option value="" disabled>Оберіть спосіб</option><option v-for="item in options.payment" :key="item.code" :value="item.code">{{ item.label }}</option></select></label>
        <button type="button" @click="step = 2">Назад</button><button class="account-primary" :disabled="busy || !options?.ready">Перевірити замовлення</button>
      </form>
      <div v-if="step === 4 && quote">
        <h2>Перевірте перед підтвердженням</h2>
        <p>{{ form.first_name }} {{ form.last_name }} · {{ form.phone }} · {{ form.email }}</p>
        <p>{{ method?.label }} · {{ form.delivery_city }}, {{ form.delivery_destination }}</p><p>Оплата: {{ payment?.label }}</p>
        <ul><li v-for="item in quote.items" :key="item.product_id">{{ item.name }} · {{ item.quantity }} × {{ Number(item.price).toFixed(2) }} ₴</li></ul>
        <p>Товари: {{ Number(quote.subtotal).toFixed(2) }} ₴ · Доставка: {{ Number(quote.delivery_amount).toFixed(2) }} ₴</p>
        <h3>Разом: {{ Number(quote.total_amount).toFixed(2) }} ₴</h3>
        <div class="account-tabs"><button :disabled="busy" @click="step = 3">Назад</button><button class="account-primary" :disabled="busy" @click="submit">{{ busy ? 'Створення…' : 'Створити замовлення' }}</button></div>
      </div>
    </template>
  </section>
</template>
<style scoped>.checkout-steps { display: flex; flex-wrap: wrap; gap: 28px; padding-left: 22px; } [aria-current=step] { font-weight: bold; text-decoration: underline; text-underline-offset: 6px; }</style>
