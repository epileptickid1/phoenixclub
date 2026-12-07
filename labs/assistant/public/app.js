const get = selector => document.querySelector(selector)
const transcript = get('#transcript')
const events = get('#events')
const question = get('#question')
const ask = get('#ask')
const cancel = get('#cancel')
const status = get('#support-status')
const login = get('#login')
const signedIn = get('#signed-in')
const draft = get('#draft')
const preview = get('#preview')
const send = get('#send')
const logout = get('#logout')
const history = []
const tools = {
  list_categories: 'Категорії', list_platforms: 'Платформи',
  search_products: 'Пошук товарів', get_product: 'Картка товару',
  send_support_message: 'Надсилання працівнику',
}
let bearer
let expiry
let confirmation
let controller

async function checkModel() {
  try {
    const response = await fetch('/api/model')
    const { ready, model } = await response.json()
    get('#model').dataset.ready = ready
    get('#model').textContent = ready ? model + ' · локальна модель' : 'Ollama або модель ще не запущені'
  } catch {
    get('#model').textContent = 'Стан локальної моделі невідомий'
  }
}
void checkModel()

function bubble(role, text = '') {
  const entry = document.createElement('div')
  entry.className = 'bubble ' + role
  const label = document.createElement('small')
  label.textContent = { user: 'Ви', assistant: 'Асистент', error: 'Стан запиту' }[role]
  const content = document.createElement('span')
  content.textContent = text
  entry.append(label, content)
  transcript.append(entry)
  transcript.scrollTop = transcript.scrollHeight
  return content
}

function request(path, body, token, signal) {
  const headers = { 'Content-Type': 'application/json' }
  if (token) headers.Authorization = 'Bearer ' + token
  return fetch(path, { method: 'POST', headers, body: JSON.stringify(body), signal })
}

async function json(response) {
  const data = await response.json()
  if (!response.ok) throw new Error(data.error)
  return data
}

async function receive(response, onEvent) {
  if (!response.ok || !response.body) await json(response)
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) throw new Error('Потік перервано. Перевірте, чи працює локальний сервіс.')
      buffer += value
      let separator = buffer.indexOf('\n\n')
      while (separator !== -1) {
        const frame = buffer.slice(0, separator).split('\n')
        buffer = buffer.slice(separator + 2)
        const name = frame.find(line => line.startsWith('event: '))?.slice(7)
        if (name) {
          const payload = JSON.parse(frame.find(line => line.startsWith('data: ')).slice(6))
          if (name === 'error') throw new Error(payload.message)
          if (name === 'done') return
          onEvent(name, payload)
        }
        separator = buffer.indexOf('\n\n')
      }
    }
  } finally {
    await reader.cancel()
  }
}

function log(name, value) {
  const entry = document.createElement('li')
  const tool = tools[value.name] ?? value.name
  if (name === 'progress') {
    entry.textContent = ({
      'Connecting to catalogue tools': 'Підключення до інструментів каталогу',
      'Generating locally': 'Локальна модель готує відповідь',
      'Generating a reply with catalogue data': 'Локальна модель опрацьовує дані',
      'Connecting to test-shop support': 'Підключення до підтримки тестового магазину',
      'Skipped an unavailable tool': 'Виклик недоступного інструмента пропущено',
    })[value.message] ?? value.message
  } else {
    const details = document.createElement('details')
    const summary = document.createElement('summary')
    summary.textContent = tool + (name === 'tool_call' ? ' · виклик' : value.ok ? ' · результат' : ' · помилка')
    const data = name === 'tool_call' ? value.arguments : value.data
    if (data === undefined) {
      entry.textContent = summary.textContent
    } else {
      const pre = document.createElement('pre')
      pre.textContent = JSON.stringify(data, null, 2)
      details.append(summary, pre)
      entry.append(details)
    }
  }
  events.append(entry)
  events.scrollTop = events.scrollHeight
}

get('#chat').addEventListener('submit', async event => {
  event.preventDefault()
  const text = question.value.trim()
  if (!text || controller) return
  transcript.querySelector('.start')?.remove()
  events.replaceChildren()
  history.push({ role: 'user', content: text })
  bubble('user', text)
  question.value = ''
  ask.disabled = true
  cancel.hidden = false
  controller = new AbortController()
  let answer
  try {
    const response = await request('/api/chat', { history: history.slice(-5) }, undefined, controller.signal)
    await receive(response, (name, value) => {
      if (name === 'token') {
        answer ??= bubble('assistant')
        answer.append(value.text)
        transcript.scrollTop = transcript.scrollHeight
      } else {
        log(name, value)
      }
    })
    if (answer?.textContent.trim()) history.push({ role: 'assistant', content: answer.textContent.trim().slice(0, 1500) })
    history.splice(0, Math.max(0, history.length - 5))
  } catch (error) {
    history.pop()
    bubble('error', controller.signal.aborted ? 'Відповідь зупинено.' : error.message)
    if (!controller.signal.aborted) void checkModel()
  } finally {
    controller = undefined
    ask.disabled = false
    cancel.hidden = true
    question.focus()
  }
})
cancel.addEventListener('click', () => controller?.abort())
document.querySelectorAll('[data-prompt]').forEach(button => button.addEventListener('click', () => {
  question.value = button.dataset.prompt
  question.focus()
}))

function clearPreview() {
  confirmation = undefined
  get('#message-preview').textContent = ''
  preview.hidden = true
  draft.hidden = false
}

function showLogin() {
  clearTimeout(expiry)
  bearer = undefined
  clearPreview()
  draft.reset()
  login.hidden = false
  signedIn.hidden = true
}

login.addEventListener('submit', async event => {
  event.preventDefault()
  const submit = login.querySelector('button')
  submit.disabled = true
  const fields = Object.fromEntries(new FormData(login))
  try {
    const data = await json(await request('/api/session', fields))
    bearer = data.token
    login.hidden = true
    signedIn.hidden = false
    status.textContent = 'Ви увійшли до тестового акаунта.'
    expiry = setTimeout(() => {
      showLogin()
      status.textContent = 'Сеанс завершився. Увійдіть знову.'
    }, data.expiresInSeconds * 1000)
    draft.elements.body.focus()
  } catch (error) {
    status.textContent = error.message
  } finally {
    login.elements.password.value = ''
    submit.disabled = false
  }
})
logout.addEventListener('click', async () => {
  const token = bearer
  showLogin()
  status.textContent = 'Ви вийшли з асистента.'
  try {
    await fetch('/api/session', { method: 'DELETE', headers: { Authorization: 'Bearer ' + token } })
  } catch {
    status.textContent = 'Локальний сеанс очищено. Сервер асистента недоступний.'
  }
})
draft.addEventListener('submit', async event => {
  event.preventDefault()
  const submit = draft.querySelector('button')
  submit.disabled = true
  try {
    const data = await json(await request('/api/support/preview', { body: draft.elements.body.value }, bearer))
    confirmation = data.confirmationId
    get('#message-preview').textContent = data.body
    draft.hidden = true
    preview.hidden = false
    status.textContent = 'Підтвердження діє дві хвилини.'
    send.focus()
  } catch (error) {
    status.textContent = error.message
  } finally {
    submit.disabled = false
  }
})
get('#edit').addEventListener('click', () => {
  clearPreview()
  status.textContent = ''
  draft.elements.body.focus()
})
send.addEventListener('click', async () => {
  const confirmationId = confirmation
  if (!confirmationId) return
  confirmation = undefined
  send.disabled = true
  get('#edit').disabled = true
  logout.disabled = true
  try {
    let messageId
    await receive(await request('/api/support/confirm', { confirmationId }, bearer), (name, value) => {
      if (name === 'tool_result' && value.ok) messageId = value.data.id
      log(name, value)
    })
    status.textContent = 'Повідомлення надіслано. Номер ' + messageId + '.'
    draft.reset()
  } catch (error) {
    status.textContent = error.message
  } finally {
    clearPreview()
    send.disabled = false
    get('#edit').disabled = false
    logout.disabled = false
  }
})
