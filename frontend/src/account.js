import axios from 'axios';
import { ref } from 'vue';

export const account = ref(null);
export const customerApi = axios.create({ baseURL: '/api', withCredentials: true });
let csrf;
customerApi.interceptors.request.use(async (config) => {
  if (!['get', 'head', 'options'].includes(config.method || 'get')) {
    if (!csrf) csrf = customerApi.get('/account/csrf').then(({ data }) => data.csrf_token).catch((error) => { csrf = null; throw error; });
    config.headers['X-CSRF-Token'] = await csrf;
  }
  return config;
});
customerApi.interceptors.response.use((response) => response, (error) => {
  if (error.response?.status === 403) csrf = null;
  throw error;
});
export async function refreshAccount() {
  try { account.value = (await customerApi.get('/account/me')).data; }
  catch (error) { if (error.response?.status === 401) account.value = null; else throw error; }
  return account.value;
}
export async function logout() {
  await customerApi.post('/account/logout');
  account.value = null;
  csrf = null;
  sessionStorage.removeItem('checkout_draft');
  // Cart and retry keys intentionally survive logout and authentication.
}
export function safeReturn(value) {
  return ['/checkout', '/account', '/repairs'].includes(value) ? value : '/account';
}
export function accountError(error) {
  const detail = error.response?.data?.detail;
  const messages = {
    LOGIN_BAD_CREDENTIALS: 'Невірна електронна пошта або пароль.',
    REGISTER_USER_ALREADY_EXISTS: 'Такий обліковий запис уже існує. Увійдіть або відновіть пароль.',
    RESET_PASSWORD_BAD_TOKEN: 'Посилання недійсне або прострочене. Запросіть нове.',
    VERIFY_USER_BAD_TOKEN: 'Посилання недійсне або прострочене. Запросіть нове.',
  };
  if (Array.isArray(detail)) return detail.map((item) => item.msg).join('; ');
  if (detail && typeof detail === 'object') return detail.reason || 'Перевірте введені дані.';
  return messages[detail] || detail || 'Не вдалося з’єднатися. Спробуйте ще раз.';
}
