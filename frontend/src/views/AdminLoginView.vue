<script setup>
import { ref } from 'vue';
import { useRouter } from 'vue-router';

const router = useRouter();
const password = ref('');
const error = ref('');

const handleLogin = () => {
  if (password.value === 'admin123') { // тестовий пароль входу
    localStorage.setItem('admin_token', 'phoenix_admin_secret_2026');
    router.push('/admin');
  } else {
    error.value = 'Невірний пароль доступу';
  }
};
</script>

<template>
  <div class="login-wrapper">
    <div class="login-card">
      <h2>ВХІД ДО ПАНЕЛІ УПРАВЛІННЯ</h2>
      <p>Введіть ключ адміністратора для управління каталогом</p>
      <form @submit.prevent="handleLogin">
        <input v-model="password" type="password" placeholder="Пароль доступу" required />
        <span v-if="error" class="err">{{ error }}</span>
        <button type="submit">УВІЙТИ</button>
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
.err {
  color: red;
  font-size: 0.75rem;
  display: block;
  margin-bottom: 8px;
}
</style>