import axios from 'axios';
import { ref } from 'vue';

export const account = ref(null);
export const customerApi = axios.create({ baseURL: '/api', withCredentials: true });
const CSRF_ERROR = 'Refresh the page and try again (CSRF)';
let csrfCookieName;
let csrfRequest;

function readCsrfCookie() {
  if (!csrfCookieName || typeof document === 'undefined') return null;
  const prefix = csrfCookieName + '=';
  const cookie = document.cookie.split(';').map(value => value.trim()).find(value => value.startsWith(prefix));
  return cookie?.slice(prefix.length);
}

function fetchCsrfToken() {
  if (!csrfRequest) {
    csrfRequest = customerApi.get('/account/csrf').then(({ data }) => {
      csrfCookieName = data.csrf_cookie;
      return data.csrf_token;
    }).finally(() => { csrfRequest = null; });
  }
  return csrfRequest;
}

export async function withCsrf(config) {
  if (!['get', 'head', 'options'].includes(config.method || 'get')) {
    let token = config.csrfRetried ? null : readCsrfCookie();
    if (!token) {
      const issuedToken = await fetchCsrfToken();
      // A concurrent tab may have set a newer cookie while this request was in flight.
      token = readCsrfCookie() || issuedToken;
    }
    config.headers['X-CSRF-Token'] = token;
  }
  return config;
}

export function retryCsrf(client, error) {
  const { config, response } = error;
  // The server checks CSRF before the handler, so this rejection is safe to retry once.
  if (config && !config.csrfRetried && response?.status === 403 && response.data?.detail === CSRF_ERROR) {
    return client.request({ ...config, csrfRetried: true });
  }
  throw error;
}

customerApi.interceptors.request.use(withCsrf);
customerApi.interceptors.response.use(undefined, error => retryCsrf(customerApi, error));
export async function refreshAccount() {
  try { account.value = (await customerApi.get('/account/me')).data; }
  catch (error) { if (error.response?.status === 401) account.value = null; else throw error; }
  return account.value;
}
export async function logout() {
  await customerApi.post('/account/logout');
  account.value = null;
  sessionStorage.removeItem('checkout_draft');
  // Cart and retry keys intentionally survive logout and authentication.
}
export const STORE_CHAT_PATH = '/account?section=chat';

export function safeReturn(value) {
  return ['/checkout', '/account', STORE_CHAT_PATH, '/repairs'].includes(value) ? value : '/account';
}
export function accountError(error) {
  const detail = error.response?.data?.detail;
  const messages = {
    LOGIN_BAD_CREDENTIALS: 'Невірна електронна пошта або пароль.',
    REGISTER_USER_ALREADY_EXISTS: 'Такий обліковий запис уже існує. Увійдіть або відновіть пароль.',
    RESET_PASSWORD_BAD_TOKEN: 'Посилання недійсне або прострочене. Запросіть нове.',
    VERIFY_USER_BAD_TOKEN: 'Посилання недійсне або прострочене. Запросіть нове.',
    ORIGIN_NOT_ALLOWED: 'Адреса, за якою відкрито сайт, не дозволена. Відкрийте офіційну адресу магазину або повідомте адміністратора. Це не помилка пошти чи пароля.',
    'Untrusted origin': 'Адреса сайту не дозволена. Відкрийте сайт через localhost замість 127.0.0.1 або повідомте адміністратора.',
    [CSRF_ERROR]: 'Сеанс форми застарів. Оновіть сторінку та спробуйте ще раз.',
  };
  if (Array.isArray(detail)) return detail.map((item) => {
    const field = item.loc?.at(-1);
    if (field === 'email') return 'Вкажіть коректну електронну пошту, наприклад name@yahoo.com.';
    if (field === 'password') return 'Пароль має містити від 12 до 128 символів.';
    return item.msg;
  }).join('; ');
  if (detail && typeof detail === 'object') return messages[detail.code] || detail.message || detail.reason || 'Перевірте введені дані.';
  return messages[detail] || detail || 'Не вдалося з’єднатися. Спробуйте ще раз.';
}
