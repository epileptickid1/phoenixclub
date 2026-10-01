<script setup>
import { useRouter } from 'vue-router';
const router = useRouter();
</script>

<template>
  <div class="not-found">
    <h1>404</h1>
    <p>СТОРІНКУ НЕ ЗНАЙДЕНО</p>
    <button @click="router.push('/')" class="btn-home">ПОВЕРНУТИСЬ НА ГОЛОВНУ</button>
  </div>
</template>

<style scoped>
.not-found {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 50vh;
  text-align: center;
}

h1 {
  font-size: 6rem;
  font-weight: 900;
  color: #e5e7eb;
  line-height: 1;
  margin-bottom: 8px;
}

p {
  font-size: 0.9rem;
  font-weight: 800;
  letter-spacing: 0.08em;
  color: var(--text-muted);
  margin-bottom: 32px;
}

.btn-home {
  background: #111827;
  color: #ffffff;
  border: none;
  padding: 14px 28px;
  font-weight: 800;
  font-size: 0.8rem;
  letter-spacing: 0.05em;
  cursor: pointer;
}

.btn-home:hover {
  background: var(--accent-orange);
}
</style>
