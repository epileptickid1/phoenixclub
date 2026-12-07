import { ref } from 'vue';
import api, { STAFF_MARKER } from './api.js';

export const isAdmin = ref(false);
let generation = 0;
export function clearAdminSession() {
  generation++;
  localStorage.removeItem(STAFF_MARKER);
  isAdmin.value = false;
}
export async function refreshAdminSession() {
  const current = ++generation;
  localStorage.removeItem('auth_token'); // Remove credentials left by pre-0009 browsers.
  const login = localStorage.getItem(STAFF_MARKER);
  if (!login) { isAdmin.value = false; return; }
  try {
    const valid = (await api.get('/admin/session')).data.is_admin === true;
    if (current === generation && localStorage.getItem(STAFF_MARKER) === login) isAdmin.value = valid;
  } catch { if (current === generation) isAdmin.value = false; }
}
