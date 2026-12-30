<script setup>
import { computed } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'

const props = defineProps({
  source: { type: String, default: '' },
  emptyText: { type: String, default: '暂无内容' },
  compact: { type: Boolean, default: false },
})

const html = computed(() => {
  const source = props.source || ''
  if (!source.trim()) return ''
  const rendered = marked.parse(source, {
    gfm: true,
    breaks: true,
    async: false,
  })
  return DOMPurify.sanitize(String(rendered), {
    ADD_ATTR: ['target', 'rel'],
  })
})

function handleClick(event) {
  const image = event.target.closest('img')
  if (image) {
    window.open(image.currentSrc || image.src, '_blank', 'noopener,noreferrer')
    return
  }
  const link = event.target.closest('a')
  if (!link || !link.getAttribute('href')) return
  event.preventDefault()
  window.open(link.href, '_blank', 'noopener,noreferrer')
}
</script>

<template>
  <div
    v-if="html"
    class="markdown-body"
    :class="{ compact }"
    @click="handleClick"
    v-html="html"
  ></div>
  <div v-else class="markdown-empty">{{ emptyText }}</div>
</template>
