<script setup>
import { computed } from 'vue'

const props = defineProps({ text: { type: String, required: true } })
const tokens = computed(() => {
  const pattern = /(`[^`\n]+`|\*\*[^*\n]+\*\*|\*[^*\n]+\*)/g
  return props.text.split(pattern).map((part, index) => {
    if (index % 2 === 0) return { tag: 'span', text: part }
    if (part.startsWith('**')) return { tag: 'strong', text: part.slice(2, -2) }
    return { tag: part.startsWith('`') ? 'code' : 'em', text: part.slice(1, -1) }
  })
})
</script>

<template>
  <component v-for="(token, index) in tokens" :is="token.tag" :key="index">{{ token.text }}</component>
</template>
