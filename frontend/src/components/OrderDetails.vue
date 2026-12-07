<script setup>
defineProps({ order: { type: Object, required: true } });
const paymentLabels = { unknown: 'Невідомо (попереднє замовлення)', unpaid: 'Не оплачено', paid: 'Оплачено', failed: 'Помилка оплати', refunded: 'Повернено' };
</script>
<template>
  <article class="order-detail"><h2>Замовлення #{{ order.id }}</h2>
    <p>Виконання: {{ order.status }} · Оплата: {{ paymentLabels[order.payment_status] || order.payment_status }}</p>
    <div class="order-info"><section><h3>Одержувач</h3>
    <p>{{ order.contact.first_name }} {{ order.contact.last_name }} · {{ order.contact.phone }} · {{ order.contact.email }}</p>
    </section><section><h3>Доставка й оплата</h3>
    <p v-if="order.delivery">{{ order.delivery.label }} · {{ order.delivery.city }}, {{ order.delivery.destination }}</p>
    <p v-if="order.payment_method">Спосіб оплати: {{ order.payment_method }}</p>
    </section></div>
    <h3>Товари в замовленні</h3>
    <ul class="order-lines"><li v-for="item in order.items" :key="item.product_id"><strong>{{ item.name }}</strong><span>{{ item.quantity }} × {{ Number(item.price).toFixed(2) }} ₴</span></li></ul>
    <p>Доставка: {{ Number(order.delivery_amount).toFixed(2) }} ₴ · Разом: <strong>{{ Number(order.total_amount).toFixed(2) }} ₴</strong></p>
    <h3>Історія замовлення</h3><ol class="event-timeline"><li v-for="event in order.history" :key="event.id"><time>{{ new Date(event.created_at).toLocaleString('uk-UA') }}</time><strong>{{ event.status }}</strong><p>{{ event.note }}</p></li></ol>
  </article>
</template>
<style scoped>
.order-detail { overflow-wrap: anywhere; }
.order-info { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 24px; margin: 24px 0; padding: 20px; background: #f7f7f8; }
.order-info p { overflow-wrap: anywhere; line-height: 1.6; }
.order-lines { list-style: none; padding: 0; }
.order-lines li { display: flex; justify-content: space-between; gap: 16px; padding: 14px 0; border-bottom: 1px solid #ddd; }
.order-lines strong { min-width: 0; }
.event-timeline { list-style: none; border-left: 2px solid #e76320; padding-left: 20px; margin: 20px 0; }
.event-timeline li { margin: 18px 0; }
.event-timeline strong { display: block; margin: 6px 0; }
time { color: #666; font-size: .85rem; }
@media(max-width:600px) { .order-info { grid-template-columns:1fr; } .order-lines li { flex-direction:column; } }
</style>
