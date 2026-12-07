<script setup>
import { computed, ref, watchEffect } from 'vue'

const props = defineProps({
  shapes: { type: Array, required: true },
  author: { type: String, required: true },
  flashes: { type: Object, required: true },
  readOnly: Boolean,
})
const emit = defineEmits(['draw', 'remove'])
const tools = { pen: 'Олівець', arrow: 'Стрілка', box: 'Прямокутник' }
const colors = { '#245db2': 'Синій', '#166454': 'Зелений', '#a8402b': 'Цегляний', '#22334a': 'Графітовий' }
const tool = ref('pen')
const color = ref('#245db2')
const canvas = ref(null)
const preview = ref(null)
const lastOwn = computed(() => props.shapes.findLast((shape) => shape.user === props.author))
let pointer = null

function drawShape(context, shape, remote = false) {
  const [start, ...rest] = shape.points
  const end = rest.at(-1) || start
  context.save()
  context.strokeStyle = shape.color
  context.lineWidth = remote ? 4.5 : 3
  context.lineCap = 'round'
  context.lineJoin = 'round'
  if (remote) {
    context.shadowColor = shape.color
    context.shadowBlur = 12
  }
  context.beginPath()
  context.moveTo(...start)
  if (shape.tool === 'box') {
    context.rect(...start, end[0] - start[0], end[1] - start[1])
  } else {
    for (const point of rest) context.lineTo(...point)
    if (shape.tool === 'arrow') {
      const angle = Math.atan2(end[1] - start[1], end[0] - start[0])
      for (const direction of [-0.52, 0.52]) {
        context.moveTo(...end)
        context.lineTo(end[0] - 14 * Math.cos(angle + direction), end[1] - 14 * Math.sin(angle + direction))
      }
    }
  }
  context.stroke()
  context.restore()
}

watchEffect(() => {
  const element = canvas.value
  if (!element) return
  const context = element.getContext('2d')
  context.clearRect(0, 0, element.width, element.height)
  for (const shape of props.shapes) drawShape(context, shape, Boolean(props.flashes[shape.id]))
  if (preview.value) drawShape(context, preview.value)
})

function coordinate(event) {
  const rect = canvas.value.getBoundingClientRect()
  return [[event.clientX - rect.left, rect.width, 900], [event.clientY - rect.top, rect.height, 540]]
    .map(([offset, length, limit]) => Math.max(0, Math.min(limit, Math.round(limit * offset / length))))
}

function begin(event) {
  if (props.readOnly || event.button !== 0 || pointer !== null) return
  pointer = event.pointerId
  canvas.value.setPointerCapture(pointer)
  preview.value = { tool: tool.value, color: color.value, points: [coordinate(event)] }
}

function update(event) {
  if (event.pointerId !== pointer || !preview.value) return
  const point = coordinate(event)
  const { points } = preview.value
  const [lastX, lastY] = points.at(-1)
  if (point[0] === lastX && point[1] === lastY) return
  if (preview.value.tool !== 'pen') preview.value.points = [points[0], point]
  else if (points.length < 192) points.push(point)
  else {
    preview.value.points = [...points.filter((_, index) => index % 2 === 0), point]
  }
}

function end(event) {
  if (event.pointerId !== pointer) return
  update(event)
  if (preview.value?.points.length > 1) emit('draw', preview.value)
  cancel(event)
}

function cancel(event) {
  if (event.pointerId !== pointer) return
  pointer = null
  preview.value = null
}
</script>

<template>
  <div class="board-wrap">
    <div class="board-tools" aria-label="Інструменти дошки">
      <div class="tool-group" aria-label="Вид фігури">
        <button v-for="(label, value) in tools" :key="value" type="button" :aria-pressed="tool === value" @click="tool = value">{{ label }}</button>
      </div>
      <div class="tool-group colors" aria-label="Колір фігури">
        <button
          v-for="(label, value) in colors"
          :key="value"
          type="button"
          class="swatch"
          :data-color="label"
          :aria-label="label"
          :aria-pressed="color === value"
          @click="color = value"
        />
      </div>
      <button type="button" :disabled="!lastOwn || readOnly" @click="emit('remove', lastOwn.id)">Видалити останню мою фігуру</button>
    </div>
    <canvas ref="canvas" width="900" height="540" aria-label="Спільне полотно для малювання"
      @pointerdown="begin" @pointermove="update" @pointerup="end" @pointercancel="cancel" @lostpointercapture="cancel"
    >Спільне полотно потребує підтримки Canvas.</canvas>
    <p class="board-foot">Фігур на дошці: <output data-testid="shape-count">{{ shapes.length }}</output></p>
  </div>
</template>
