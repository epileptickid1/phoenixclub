import { computed, onMounted, onUnmounted, ref } from 'vue'

const messages = {
  invalid_login: 'Перевірте ім’я і пароль демонстраційного облікового запису.',
  login_required: 'Сеанс завершився. Увійдіть знову.',
  origin_forbidden: 'Відкрийте студію через її локальну адресу.',
  room_forbidden: 'Ваш обліковий запис не входить до цього простору.',
  premium_required: 'Для дошки потрібен план Premium.',
  plan_forbidden: 'План може змінювати власник простору.',
  plan_changed: 'План уже змінився. Перевірте поточний план і повторіть дію.',
  order_changed: 'Порядок уже змінився. Перемістіть блок ще раз у новому порядку.',
  block_changed: 'Текст блоку вже оновив інший учасник.',
  block_removed: 'Інший учасник видалив цей блок.',
  block_limit: 'Документ містить до 40 блоків. Видаліть зайві блоки й повторіть дію.',
  board_limit: 'На дошці можна зберегти до 140 фігур. Видаліть свій останній штрих або фігуру.',
  shape_removed: 'Цей штрих уже видалено.',
  shape_forbidden: 'Видаляти можна власні штрихи й фігури.',
  offline: 'Немає зв’язку. Зміни можна повторити після відновлення з’єднання.',
}

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function api(path, options = {}) {
  const { method = 'GET', body, signal } = options
  let response
  try {
    response = await fetch(path, {
      method, signal, headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw Object.assign(new Error(messages.offline), { temporary: true })
  }
  if (response.status === 204) return null
  if (response.status >= 500) throw Object.assign(new Error(messages.offline), { temporary: true })
  const data = await response.json()
  if (!response.ok) {
    throw Object.assign(new Error(messages[data.detail] || 'Сервер відхилив дію.'), {
      status: response.status, code: data.detail,
    })
  }
  return data
}

function loadDrafts(key) {
  try {
    return JSON.parse(localStorage.getItem(key) || '{}')
  } catch {
    return {}
  }
}

export function useStudio() {
  const profile = ref(null)
  const state = ref(null)
  const drafts = ref({})
  const activities = ref([])
  const flashes = ref({})
  const online = ref(false)
  const status = ref('')
  const starting = ref(true)
  const writing = ref(0)
  const retry = ref(null)
  const clientId = crypto.randomUUID()
  const draftCount = computed(() => Object.keys(drafts.value).length)
  const saving = new Set()
  const draftTimers = new Map()
  const flashTimers = new Map()
  let storageKey = ''
  let generation = 0
  let syncController
  let writeQueue = Promise.resolve()

  function persistDrafts() {
    try {
      localStorage.setItem(storageKey, JSON.stringify(drafts.value))
    } catch {
      status.value = 'Браузер не зміг зберегти локальну чернетку. Залиште вкладку відкритою.'
    }
  }

  function accept(snapshot) {
    if (!snapshot || snapshot.version <= (state.value?.version ?? -1)) return
    if (state.value) {
      const changes = snapshot.events.filter((event) => event.version > state.value.version && event.client !== clientId)
      activities.value = [...changes.reverse(), ...activities.value].slice(0, 8)
      for (const event of changes) {
        if (!event.target) continue
        flashes.value[event.target] = event.version
        clearTimeout(flashTimers.get(event.target))
        flashTimers.set(event.target, setTimeout(() => {
          delete flashes.value[event.target]
          flashTimers.delete(event.target)
        }, 3200))
      }
    }
    state.value = snapshot
  }

  function endSession() {
    generation += 1
    syncController?.abort()
    for (const timer of [...draftTimers.values(), ...flashTimers.values()]) clearTimeout(timer)
    draftTimers.clear()
    flashTimers.clear()
    saving.clear()
    writeQueue = Promise.resolve()
    profile.value = null
    state.value = null
    drafts.value = {}
    retry.value = null
    activities.value = []
    flashes.value = {}
    writing.value = 0
    online.value = false
  }

  function resumePendingDrafts() {
    for (const [id, draft] of Object.entries(drafts.value)) {
      if (!draft.conflict) scheduleSave(id, 0)
    }
  }

  async function sync(current, id) {
    while (id === generation) {
      const controller = new AbortController()
      syncController = controller
      try {
        const after = state.value?.version ?? -1
        const snapshot = await api(`/api/rooms/${current.room}?after=${after}`, { signal: controller.signal })
        if (id !== generation) return
        accept(snapshot)
        if (!online.value) {
          online.value = true
          resumePendingDrafts()
        }
      } catch (error) {
        if (id !== generation || error.name === 'AbortError') return
        if (error.status === 401) {
          endSession()
          status.value = error.message
          return
        }
        online.value = false
        await pause(1200)
      }
    }
  }

  function beginSession(user) {
    endSession()
    profile.value = user
    storageKey = `studio.drafts.${user.room}.${user.id}`
    drafts.value = loadDrafts(storageKey)
    void sync(user, generation)
  }

  async function login(name, password) {
    status.value = ''
    starting.value = true
    try {
      beginSession(await api('/api/session', { method: 'POST', body: { name, password } }))
    } catch (error) {
      status.value = error.message
    } finally {
      starting.value = false
    }
  }

  async function logout() {
    status.value = ''
    try {
      await api('/api/session', { method: 'DELETE' })
      endSession()
    } catch (error) {
      status.value = error.message
    }
  }

  onMounted(async () => {
    try {
      beginSession(await api('/api/session'))
    } catch (error) {
      if (error.status !== 401) status.value = error.message
    } finally {
      starting.value = false
    }
  })
  onUnmounted(endSession)

  function operation(action) {
    return { request_id: crypto.randomUUID(), client_id: clientId, action }
  }

  function write(job) {
    const id = generation
    const url = `/api/rooms/${profile.value.room}/changes`
    const task = writeQueue.then(async () => {
      if (id !== generation) throw new DOMException('', 'AbortError')
      for (let attempt = 0; ; attempt += 1) {
        try {
          const result = await api(url, { method: 'POST', body: job, signal: AbortSignal.timeout(6000) })
          if (id !== generation) throw new DOMException('', 'AbortError')
          accept(result.state)
          return result
        } catch (error) {
          if (id !== generation) throw new DOMException('', 'AbortError')
          if (!error.temporary || attempt === 1) throw error
          await pause(250)
        }
      }
    })
    writeQueue = task.catch(() => {})
    return task
  }

  async function refresh() {
    const id = generation
    const snapshot = await api(`/api/rooms/${profile.value.room}`)
    if (id === generation) accept(snapshot)
  }

  async function change(action, prior = null) {
    const id = generation
    const job = prior || operation(action)
    status.value = ''
    writing.value += 1
    try {
      await write(job)
      if (retry.value?.request_id === job.request_id) retry.value = null
      return true
    } catch (error) {
      if (id !== generation) return false
      if (error.temporary) retry.value = job
      else if (retry.value?.request_id === job.request_id) retry.value = null
      status.value = error.message
      if (error.status === 409) await refresh().catch(() => {})
      return false
    } finally {
      if (id === generation) writing.value -= 1
    }
  }

  function scheduleSave(id, delay = 550) {
    clearTimeout(draftTimers.get(id))
    draftTimers.set(id, setTimeout(() => {
      draftTimers.delete(id)
      void saveDraft(id)
    }, delay))
  }

  function updateDraft(block, fields) {
    const previous = drafts.value[block.id]
    drafts.value[block.id] = { text: block.text, format: block.format, base: block.revision, ...previous, ...fields }
    persistDrafts()
    if (!drafts.value[block.id].conflict) scheduleSave(block.id)
  }

  async function saveDraft(blockId) {
    const id = generation
    const draft = drafts.value[blockId]
    if (!state.value || !online.value || saving.has(blockId) || !draft || draft.conflict) return
    const block = state.value.blocks.find((item) => item.id === blockId)
    if (!draft.pending) {
      if (!block || block.revision !== draft.base) {
        draft.conflict = true
        persistDrafts()
        return
      }
      draft.pending = operation({
        type: 'edit_block', block_id: blockId, base_revision: draft.base, text: draft.text, format: draft.format,
      })
      persistDrafts()
    }
    saving.add(blockId)
    const sent = draft.pending
    try {
      const result = await write(sent)
      const current = drafts.value[blockId]
      if (current?.pending?.request_id !== sent.request_id) return
      if (current.text === sent.action.text && current.format === sent.action.format) delete drafts.value[blockId]
      else {
        current.base = result.version
        current.pending = null
        scheduleSave(blockId)
      }
      persistDrafts()
    } catch (error) {
      if (id !== generation) return
      const current = drafts.value[blockId]
      if (current?.pending?.request_id !== sent.request_id) return
      if (error.temporary) {
        scheduleSave(blockId, 1800)
      } else {
        current.pending = null
        current.conflict = true
        status.value = error.message
        if (error.status === 409) await refresh().catch(() => {})
      }
      persistDrafts()
    } finally {
      if (id === generation) saving.delete(blockId)
    }
  }

  function discardDraft(id) {
    delete drafts.value[id]
    persistDrafts()
  }

  function resolveDraft(block) {
    updateDraft(block, { conflict: false, pending: null, base: block.revision })
    status.value = ''
  }

  return {
    profile, state, drafts, draftCount, activities, flashes, online, status, starting, writing, retry,
    login, logout, change, updateDraft, resolveDraft, discardDraft,
  }
}
