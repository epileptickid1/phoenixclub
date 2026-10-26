import { ref } from 'vue';
import api from './api';

export const isAdmin = ref(false);
export async function refreshAdminSession() {
  if (!localStorage.getItem('auth_token')) { isAdmin.value = false; return; }
  try { isAdmin.value = (await api.get('/admin/session')).data.is_admin === true; }
  catch { isAdmin.value = false; }
}
