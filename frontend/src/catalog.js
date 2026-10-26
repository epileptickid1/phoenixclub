import { ref } from 'vue';
import api from './api';

export const categories = ref([]);
export const categoriesError = ref('');
export async function loadCategories() {
  try {
    categories.value = (await api.get('/categories')).data;
    categoriesError.value = '';
  } catch {
    categoriesError.value = 'Не вдалося завантажити категорії';
  }
}
