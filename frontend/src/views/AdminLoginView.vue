<script setup>
import { ref } from 'vue';
import { useRouter } from 'vue-router';
import api, { STAFF_MARKER } from '../api';

const router = useRouter();
const username = ref('');
const password = ref('');
const error = ref('');
const loading = ref(false);

const handleLogin = async () => {
  try {
    loading.value = true;
    error.value = '';
    await api.post('/auth/login?browser=true', {
      username: username.value,
      password: password.value,
    });
    localStorage.setItem(STAFF_MARKER, crypto.randomUUID());
    router.push('/admin');
  } catch (err) {
    if (err.response?.status === 401) {
      error.value = 'Невірне ім\'я користувача або пароль';
    } else if (err.response?.status === 429) {
      error.value = 'Забагато спроб. Зачекайте хвилину.';
    } else {
      error.value = 'Помилка з\'єднання з сервером';
    }
  } finally {
    loading.value = false;
  }
};
</script>

<template>
  <div class="login-wrapper">
    <div class="login-card">
      <h2>ВХІД ДО ПАНЕЛІ УПРАВЛІННЯ</h2>
      <p>Введіть облікові дані адміністратора</p>
      <form @submit.prevent="handleLogin">
        <input v-model="username" type="text" placeholder="Ім'я користувача" required autocomplete="username" />
        <input v-model="password" type="password" placeholder="Пароль" required autocomplete="current-password" />
        <span v-if="error" class="err">{{ error }}</span>
        <button type="submit" :disabled="loading">
          {{ loading ? 'ВХІД...' : 'УВІЙТИ' }}
        </button>
      </form>
    </div>
  </div>
</template>

<style scoped>
.login-wrapper {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 50vh;
}
.login-card {
  background: #ffffff;
  border: 2px solid var(--border-dark);
  padding: 32px;
  width: 100%;
  max-width: 400px;
}
h2 {
  font-size: 1.1rem;
  font-weight: 900;
  margin-bottom: 8px;
}
p {
  font-size: 0.8rem;
  color: var(--text-muted);
  margin-bottom: 20px;
}
input {
  width: 100%;
  border: 1px solid var(--border-dark);
  padding: 10px;
  margin-bottom: 12px;
}
button {
  width: 100%;
  background: var(--accent-orange);
  color: #fff;
  border: none;
  padding: 10px;
  font-weight: 800;
  cursor: pointer;
}
button:disabled {
  background: #d1d5db;
  cursor: not-allowed;
}
.err {
  color: #dc2626;
  font-size: 0.75rem;
  font-weight: 600;
  display: block;
  margin-bottom: 8px;
}
</style>
