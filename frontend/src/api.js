import axios from 'axios';
import { retryCsrf, withCsrf } from './account.js';

export const STAFF_MARKER = 'phoenix_staff_login';
const api = axios.create({ baseURL: '/api', withCredentials: true });

api.interceptors.request.use(async config => {
  if (!config.csrfRetried) config.staffLogin = localStorage.getItem(STAFF_MARKER);
  await withCsrf(config);
  if (config.csrfRetried && config.staffLogin !== localStorage.getItem(STAFF_MARKER)) {
    throw new axios.CanceledError('Staff session changed');
  }
  return config;
});

api.interceptors.response.use(response => response, error => {
  if (Array.isArray(error.response?.data?.detail)) {
    error.response.data.detail = error.response.data.detail.map(item => item.msg).join('; ');
  }
  // An old tab/request must not end a later login. The marker contains no credential.
  if (error.response?.status === 401 && error.config?.staffLogin
      && localStorage.getItem(STAFF_MARKER) === error.config.staffLogin) {
    localStorage.removeItem(STAFF_MARKER);
    window.dispatchEvent(new Event('admin-session-ended'));
  }
  if (error.response?.status === 403 && error.config?.staffLogin === localStorage.getItem(STAFF_MARKER)) {
    return retryCsrf(api, error);
  }
  throw error;
});

export default api;
