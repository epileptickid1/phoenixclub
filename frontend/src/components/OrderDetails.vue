<script setup>
defineProps({ order: { type: Object, required: true } });
const paymentLabels = { unknown: 'Невідомо (попереднє замовлення)', unpaid: 'Не оплачено', paid: 'Оплачено', failed: 'Помилка оплати', refunded: 'Повернено' };
</script>
<template>
  <article><h2>Замовлення #{{ order.id }}</h2>
    <p>Виконання: {{ order.status }} · Оплата: {{ paymentLabels[order.payment_status] || order.payment_status }}</p>
    <p>{{ order.contact.first_name }} {{ order.contact.last_name }} · {{ order.contact.phone }} · {{ order.contact.email }}</p>
    <p v-if="order.delivery">{{ order.delivery.label }} · {{ order.delivery.city }}, {{ order.delivery.destination }}</p>
    <p v-if="order.payment_method">Спосіб оплати: {{ order.payment_method }}</p>
    <ul><li v-for="item in order.items" :key="item.product_id">{{ item.name }} · {{ item.quantity }} × {{ Number(item.price).toFixed(2) }} ₴</li></ul>
    <p>Доставка: {{ Number(order.delivery_amount).toFixed(2) }} ₴ · Разом: <strong>{{ Number(order.total_amount).toFixed(2) }} ₴</strong></p>
    <h3>Історія</h3><ol><li v-for="event in order.history" :key="event.id">{{ new Date(event.created_at).toLocaleString('uk-UA') }} · {{ event.status }} · {{ event.note }}</li></ol>
  </article>
</template>
