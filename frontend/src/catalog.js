import { ref } from 'vue';
import api from './api';

export const categories = ref([]);
export const categoriesError = ref('');
export const platforms = ref([]);
export const platformsError = ref('');
export async function loadPlatforms() {
  try {
    platforms.value = (await api.get('/platforms')).data;
    platformsError.value = '';
  } catch {
    platformsError.value = 'Не вдалося завантажити платформи';
  }
}
export async function loadCategories() {
  try {
    categories.value = (await api.get('/categories')).data;
    categoriesError.value = '';
  } catch {
    categoriesError.value = 'Не вдалося завантажити категорії';
  }
}
