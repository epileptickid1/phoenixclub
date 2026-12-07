<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import Board from './Board.vue'
import MarkdownBlock from './MarkdownBlock.vue'
import { useStudio } from './useStudio.js'

const studio = useStudio()
const { profile, state, drafts, draftCount, activities, flashes, online, status, starting, writing, retry } = studio
const user = ref('anna')
const password = ref('')
const page = ref('document')
const editing = ref(null)
const moving = ref(null)
const dropTarget = ref(null)
const addFormat = ref('paragraph')
const blocks = computed(() => state.value?.blocks || [])
const detached = computed(() => Object.entries(drafts.value).filter(([id]) => !blocks.value.some((block) => block.id === id)))
const locked = computed(() => !online.value || writing.value > 0)
const actions = {
  add_block: 'додає блок', edit_block: 'редагує блок', remove_block: 'видаляє блок', move_block: 'переміщує блок',
  add_shape: 'малює на дошці', remove_shape: 'видаляє фігуру', set_plan: 'змінює план',
}

watch(profile, () => {
  page.value = 'document'
  editing.value = null
  password.value = ''
})

async function addBlock(format, text = '', fromDraft = null) {
  const id = crypto.randomUUID()
  if (await studio.change({ type: 'add_block', block_id: id, format, text })) {
    if (fromDraft) studio.discardDraft(fromDraft)
    editing.value = id
    await nextTick(() => document.getElementById(`text-${id}`)?.focus())
  }
}

function moveBlock(id, before) {
  const index = blocks.value.findIndex((block) => block.id === id)
  if (locked.value || index < 0 || id === before || (blocks.value[index + 1]?.id || null) === before) return
  void studio.change({ type: 'move_block', block_id: id, before_id: before, base_order: state.value.order_version })
}

function moveBy(id, step) {
  const index = blocks.value.findIndex((block) => block.id === id)
  if (index + step < 0 || index + step >= blocks.value.length) return
  moveBlock(id, blocks.value[index + (step < 0 ? -1 : 2)]?.id || null)
}

function drag(event, id) {
  moving.value = id
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', id)
}

function dragOver(event, id) {
  if (!moving.value) return
  event.preventDefault()
  event.dataTransfer.dropEffect = 'move'
  const box = event.currentTarget.getBoundingClientRect()
  dropTarget.value = { id, edge: event.clientY < box.top + box.height / 2 ? 'before' : 'after' }
}

function dragEnd() {
  moving.value = null
  dropTarget.value = null
}

function drop(event, id) {
  if (!moving.value || dropTarget.value?.id !== id) return
  event.preventDefault()
  const index = blocks.value.findIndex((block) => block.id === id)
  const before = dropTarget.value.edge === 'before' ? id : blocks.value[index + 1]?.id || null
  moveBlock(moving.value, before)
  dragEnd()
}

function draw(shape) {
  void studio.change({ type: 'add_shape', shape_id: crypto.randomUUID(), ...shape })
}

function exportMarkdown() {
  const markdown = blocks.value.map((block) => {
    const content = drafts.value[block.id] || block
    if (content.format === 'heading') return `## ${content.text}`
    if (content.format === 'code') {
      const fence = '`'.repeat(Math.max(2, ...(content.text.match(/`+/g) || []).map((run) => run.length)) + 1)
      return `${fence}\n${content.text}\n${fence}`
    }
    if (content.format === 'bullets' || content.format === 'numbered') {
      return content.text.split('\n').filter((line) => line.trim()).map((line, index) => {
        const marker = content.format === 'bullets' ? '-' : `${index + 1}.`
        return `${marker} ${line.trim()}`
      }).join('\n')
    }
    return content.text
  }).join('\n\n')
  const url = URL.createObjectURL(new Blob([markdown + '\n'], { type: 'text/markdown;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'document.md'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
</script>

<template>
  <main v-if="!profile" class="welcome">
    <div class="welcome-copy">
      <div class="brand-mark" aria-hidden="true"><span></span><span></span></div>
      <h1>Студія спільної роботи</h1>
      <p>Пишіть у спільному документі та кресліть на дошці в реальному часі.</p>
    </div>
    <form class="login" @submit.prevent="studio.login(user, password)">
      <h2>Увійти в простір</h2>
      <label for="user">Демонстраційний профіль</label>
      <select id="user" v-model="user">
        <option value="anna">Анна · Орбіта</option>
        <option value="oleh">Олег · Орбіта</option>
        <option value="iryna">Ірина · Гавань</option>
      </select>
      <label for="password">Пароль</label>
      <input id="password" v-model="password" type="password" required maxlength="96" />
      <p v-if="status" role="alert" class="notice error">{{ status }}</p>
      <button type="submit" class="primary" :disabled="starting">{{ starting ? 'Завантаження…' : 'Увійти' }}</button>
      <details class="demo-logins">
        <summary>Паролі демопрофілів</summary>
        <dl>
          <div><dt>Анна</dt><dd><code>orbit-anna</code></dd></div>
          <div><dt>Олег</dt><dd><code>orbit-oleh</code></dd></div>
          <div><dt>Ірина</dt><dd><code>harbor-iryna</code></dd></div>
        </dl>
      </details>
    </form>
  </main>

  <div v-else class="workspace">
    <header class="topbar">
      <div class="space-title">
        <div class="brand-mark small" aria-hidden="true"><span></span><span></span></div>
        <div><span class="studio-name">Студія спільної роботи</span><h1>{{ profile.room_name }}</h1></div>
      </div>
      <div class="session-controls">
        <span class="connection" :class="{ connected: online }" role="status">{{ online ? 'Підключено' : 'Підключення…' }}</span>
        <span class="identity"><span class="avatar" aria-hidden="true">{{ profile.name[0] }}</span>{{ profile.name }}</span>
        <button type="button" @click="studio.logout">Вийти</button>
      </div>
    </header>

    <main v-if="state" class="desk">
      <nav class="workspace-nav" aria-label="Розділи простору">
        <button type="button" :aria-pressed="page === 'document'" @click="page = 'document'">Документ</button>
        <button type="button" :aria-pressed="page === 'board'" @click="page = 'board'">Дошка</button>
      </nav>
      <div v-if="status || retry" class="notice error" role="alert">
        <span>{{ status }}</span>
        <button v-if="retry" type="button" :disabled="locked" @click="studio.change(null, retry)">Повторити дію</button>
      </div>
      <div class="desk-grid">
        <section v-if="page === 'document'" class="paper" aria-labelledby="document-title">
          <div class="panel-head">
            <div><h2 id="document-title">Спільний документ</h2><p>{{ blocks.length }} / 40 блоків</p></div>
            <button type="button" @click="exportMarkdown">Завантажити .md</button>
          </div>
          <TransitionGroup name="block-order" tag="div" class="blocks" @dragend="dragEnd">
            <article
              v-for="(block, index) in blocks"
              :key="block.id"
              class="doc-block"
              :class="{
                'remote-change': flashes[block.id],
                'drag-before': dropTarget?.id === block.id && dropTarget.edge === 'before',
                'drag-after': dropTarget?.id === block.id && dropTarget.edge === 'after',
                'dragging': moving === block.id,
              }"
              @dragover="dragOver($event, block.id)"
              @drop="drop($event, block.id)"
            >
              <MarkdownBlock
                :block="block" :draft="drafts[block.id]" :index="index" :first="index === 0" :last="index + 1 === blocks.length"
                :selected="editing === block.id" :read-only="locked"
                @select="editing = $event ? block.id : null" @draft="studio.updateDraft(block, $event)"
                @move="moveBy(block.id, $event)" @remove="studio.change({ type: 'remove_block', block_id: block.id, base_revision: block.revision })"
                @resolve="studio.resolveDraft(block)" @discard="studio.discardDraft(block.id)" @drag="drag($event, block.id)"
              />
            </article>
          </TransitionGroup>
          <p v-if="!blocks.length" class="empty-line">Додайте перший блок, щоб почати документ.</p>
          <div v-for="[id, draft] in detached" :key="id" class="conflict detached" role="status">
            <p>Цей блок видалив інший учасник. Ваша чернетка доступна нижче.</p>
            <pre>{{ draft.text }}</pre>
            <div class="conflict-actions">
              <button type="button" :disabled="locked" @click="addBlock(draft.format, draft.text, id)">Відновити окремим блоком</button>
              <button type="button" @click="studio.discardDraft(id)">Відкинути чернетку</button>
            </div>
          </div>
          <form class="add-block" @submit.prevent="addBlock(addFormat)">
            <label class="sr-only" for="add-format">Новий тип блоку</label>
            <select id="add-format" v-model="addFormat">
              <option value="paragraph">Абзац</option><option value="heading">Заголовок</option>
              <option value="bullets">Маркований список</option><option value="numbered">Нумерований список</option>
              <option value="code">Код</option>
            </select>
            <button type="submit" class="primary" :disabled="locked || blocks.length >= 40">Додати блок</button>
          </form>
        </section>

        <section v-else class="paper board-panel" aria-labelledby="board-title">
          <div class="panel-head"><div><h2 id="board-title">Спільна дошка</h2><p>Малюйте олівцем або додавайте фігури для схеми.</p></div></div>
          <Board v-if="state.flags.includes('board')" :shapes="state.board" :author="profile.id" :flashes="flashes" :read-only="locked"
            @draw="draw"
            @remove="studio.change({ type: 'remove_shape', shape_id: $event })"
          />
          <div v-else class="board-locked">
            <h3>Дошка доступна в Premium</h3>
            <p>{{ state.can_manage_plan ? 'Увімкніть Premium у налаштуваннях простору.' : 'Власник простору може ввімкнути Premium.' }}</p>
          </div>
        </section>

        <aside class="inspector" aria-label="Відомості про простір">
          <section class="plan" aria-labelledby="plan-title">
            <div class="aside-head"><h2 id="plan-title">План простору</h2><strong class="plan-tag">{{ state.plan === 'premium' ? 'Premium' : 'Basic' }}</strong></div>
            <p>{{ state.plan === 'premium' ? 'Документ і спільна дошка' : 'Спільний документ' }}</p>
            <button v-if="state.can_manage_plan" type="button" :disabled="locked" @click="studio.change({ type: 'set_plan', plan: state.plan === 'basic' ? 'premium' : 'basic', base_plan: state.plan_version })">
              {{ state.plan === 'basic' ? 'Увімкнути Premium' : 'Повернути Basic' }}
            </button>
          </section>
          <section class="activity" aria-labelledby="activity-title">
            <h2 id="activity-title">Дії учасників</h2>
            <div aria-live="polite">
              <p v-if="!activities.length" class="empty-line">Тут з’являться дії з інших вікон.</p>
              <ul v-else>
                <li v-for="event in activities" :key="event.version"><strong>{{ event.actor }}</strong> {{ actions[event.action] }}</li>
              </ul>
            </div>
          </section>
          <p class="save-status" role="status">{{ draftCount ? `${draftCount} чернеток у цьому браузері` : 'Документ збережено' }}</p>
        </aside>
      </div>
    </main>
    <main v-else class="desk" role="status">Завантаження простору…</main>
  </div>
</template>
