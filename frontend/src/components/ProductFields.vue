<script setup>
const model = defineModel({ required: true });
defineProps({ categories: Array, platforms: Array, prefix: { type: String, default: 'product' } });
</script>

<template>
  <div class="product-fields">
    <label :for="`${prefix}-name`">Назва товару
      <input :id="`${prefix}-name`" v-model="model.name" required maxlength="255" />
    </label>
    <div class="fields-grid">
      <label :for="`${prefix}-category`">Категорія
        <select :id="`${prefix}-category`" v-model="model.category_id" required>
          <option :value="null" disabled>Оберіть категорію</option>
          <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
        </select>
      </label>
      <label :for="`${prefix}-platform`">Платформа (необов'язково)
        <select :id="`${prefix}-platform`" v-model="model.platform_id">
          <option :value="null">Без платформи</option>
          <option v-for="p in platforms" :key="p.id" :value="p.id">{{ p.name }}</option>
        </select>
      </label>
      <label :for="`${prefix}-price`">Ціна, грн
        <input :id="`${prefix}-price`" v-model="model.price" type="number" min="0" max="99999999.99" step="0.01" required />
      </label>
      <label :for="`${prefix}-discount`">Акційна ціна, грн (необов'язково)
        <input :id="`${prefix}-discount`" v-model="model.discount_price" type="number" min="0" :max="model.price || 0" step="0.01" />
      </label>
      <label :for="`${prefix}-stock`">Кількість на складі
        <input :id="`${prefix}-stock`" v-model.number="model.stock" type="number" min="0" max="1000000" step="1" required />
      </label>
      <div class="availability" role="status">{{ Number(model.stock) > 0 ? `В наявності: ${model.stock} шт.` : 'Немає в наявності' }}
        <small>Наявність визначається кількістю. 0 — товар недоступний для замовлення.</small>
      </div>
    </div>
    <label class="condition"><input v-model="model.is_used" type="checkbox" /> Вживаний товар (Б/В)</label>
    <label :for="`${prefix}-description`">Опис
      <textarea :id="`${prefix}-description`" v-model="model.description" rows="3" maxlength="50000"></textarea>
    </label>
    <label :for="`${prefix}-specs`">Технічні характеристики
      <textarea :id="`${prefix}-specs`" v-model="model.specifications" rows="4" maxlength="50000"></textarea>
    </label>
    <p class="field-hint">ID і дата створення встановлюються автоматично.</p>
  </div>
</template>

<style scoped>
.product-fields { display: grid; gap: 18px; margin-bottom: 24px; }
.fields-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
label { display: grid; gap: 8px; font-weight: 600; }
input:not([type=checkbox]), select, textarea { width: 100%; box-sizing: border-box; padding: 12px; border: 1px solid #555; font: inherit; background: white; }
.condition { display: flex; align-items: center; }
.availability { align-self: center; font-weight: 700; }
small { display: block; font-weight: 400; margin-top: 8px; }
.field-hint { color: #555; font-size: .9rem; margin: 0; }
:is(input, select, textarea):focus-visible { outline: 3px solid #156cc4; outline-offset: 2px; }
@media(max-width: 600px) { .fields-grid { grid-template-columns: 1fr; } }
</style>
