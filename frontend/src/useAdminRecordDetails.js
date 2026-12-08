import { ref, watch } from 'vue';
import api from './api';
import { accountError } from './account';

export function useAdminRecordDetails(path) {
  const expandedId = ref(null);
  const detail = ref(null);
  const loadingDetail = ref(false);
  const detailError = ref('');
  const revision = ref(0);

  watch([expandedId, revision], async ([id], _, onCleanup) => {
    const controller = new AbortController();
    const { signal } = controller;
    onCleanup(() => controller.abort());
    detailError.value = '';
    if (detail.value?.id !== id) detail.value = null;
    if (id === null) { loadingDetail.value = false; return; }
    loadingDetail.value = true;
    try {
      const { data } = await api.get(`${path}/${id}`, { signal });
      if (!signal.aborted) detail.value = data;
    } catch (error) {
      if (!signal.aborted) detailError.value = accountError(error);
    } finally {
      if (!signal.aborted) loadingDetail.value = false;
    }
  });

  function refreshDetail() { revision.value++; }
  return { expandedId, detail, loadingDetail, detailError, refreshDetail };
}
