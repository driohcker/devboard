<script setup>
import { computed, nextTick, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Picture } from '@element-plus/icons-vue'
import { api } from '../api'
import { MAX_IMAGE_BYTES } from '../constants'
import MarkdownView from './MarkdownView.vue'

const props = defineProps({
  modelValue: { type: String, default: '' },
  requirementId: { type: [Number, String], default: null },
  placeholder: { type: String, default: '支持 Markdown 与图片…' },
  minHeight: { type: Number, default: 150 },
  defaultMode: { type: String, default: 'edit' },
})

const emit = defineEmits(['update:modelValue'])

const mode = ref('edit')
const uploading = ref(false)
const textareaRef = ref(null)
const fileInputRef = ref(null)
const initialLength = props.modelValue?.length || 0
const cursor = { start: initialLength, end: initialLength }

function initialMode() {
  if (props.defaultMode === 'preview' && props.modelValue?.trim()) return 'preview'
  if (props.defaultMode === 'auto' && props.modelValue?.trim()) return 'preview'
  return 'edit'
}

mode.value = initialMode()

const value = computed(() => props.modelValue || '')

function setMode(nextMode) {
  mode.value = nextMode
}

function emitValue(next, start = null, end = null) {
  emit('update:modelValue', next)
  nextTick(() => {
    const textarea = textareaRef.value
    if (!textarea) return
    textarea.focus()
    if (start != null) textarea.setSelectionRange(start, end ?? start)
  })
}

function onInput(event) {
  emit('update:modelValue', event.target.value)
}

function currentSelection() {
  const textarea = textareaRef.value
  if (!textarea) return { start: value.value.length, end: value.value.length }
  return { start: textarea.selectionStart, end: textarea.selectionEnd }
}

function rememberCursor() {
  const textarea = textareaRef.value
  if (!textarea) return
  cursor.start = textarea.selectionStart
  cursor.end = textarea.selectionEnd
}

function wrapSelection(before, after, placeholder) {
  const { start, end } = currentSelection()
  const selected = value.value.slice(start, end)
  const text = selected || placeholder
  const next = value.value.slice(0, start) + before + text + after + value.value.slice(end)
  const innerStart = start + before.length
  emitValue(next, innerStart, innerStart + text.length)
}

function prefixLines(prefix) {
  const { start, end } = currentSelection()
  const lineStart = value.value.lastIndexOf('\n', start - 1) + 1
  const nextBreak = value.value.indexOf('\n', end)
  const lineEnd = nextBreak === -1 ? value.value.length : nextBreak
  let block = value.value.slice(lineStart, lineEnd)
  if (!block) block = '内容'
  const nextBlock = block
    .split('\n')
    .map((line) => `${prefix}${line}`)
    .join('\n')
  const next = value.value.slice(0, lineStart) + nextBlock + value.value.slice(lineEnd)
  emitValue(next, lineStart + nextBlock.length)
}

function insertLink() {
  const { start, end } = currentSelection()
  const selected = value.value.slice(start, end) || '链接文字'
  const url = 'https://'
  const snippet = `[${selected}](${url})`
  const next = value.value.slice(0, start) + snippet + value.value.slice(end)
  const urlStart = start + selected.length + 3
  emitValue(next, urlStart, urlStart + url.length)
}

function insertCode() {
  wrapSelection('```\n', '\n```', '代码')
}

function openFilePicker() {
  if (uploading.value) return
  if (document.activeElement === textareaRef.value) rememberCursor()
  fileInputRef.value?.click()
}

function readAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result || ''))
    reader.onerror = () => reject(new Error('读取图片失败'))
    reader.readAsDataURL(file)
  })
}

function insertImageMarkdown(fileName, url) {
  const text = value.value
  const start = Math.min(cursor.start, text.length)
  const end = Math.min(Math.max(cursor.end, start), text.length)
  const alt = String(fileName || 'image').replace(/[\[\]\r\n]/g, ' ').trim() || 'image'
  const needsLeadingBreak = start > 0 && text[start - 1] !== '\n'
  const needsTrailingBreak = start < text.length && text[start] !== '\n'
  const snippet = `${needsLeadingBreak ? '\n' : ''}![${alt}](${url})${needsTrailingBreak ? '\n' : ''}`
  const next = text.slice(0, start) + snippet + text.slice(end)
  const nextCursor = start + snippet.length
  cursor.start = nextCursor
  cursor.end = nextCursor
  emitValue(next, nextCursor, nextCursor)
}

async function uploadFiles(files) {
  const images = Array.from(files || []).filter((file) => file.type?.startsWith('image/'))
  if (!images.length || uploading.value) return
  uploading.value = true
  try {
    for (const file of images) {
      if (file.size > MAX_IMAGE_BYTES) {
        ElMessage.warning(`图片「${file.name}」超过 8MB，未上传`)
        continue
      }
      const dataUrl = await readAsDataUrl(file)
      const result = await api.uploadImage({
        requirement_id: props.requirementId || null,
        filename: file.name || 'image',
        data_url: dataUrl,
      })
      insertImageMarkdown(result.filename, result.url)
    }
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    uploading.value = false
    if (fileInputRef.value) fileInputRef.value.value = ''
  }
}

function onFileChange(event) {
  uploadFiles(event.target.files)
}

function onPaste(event) {
  const files = Array.from(event.clipboardData?.files || []).filter((file) =>
    file.type?.startsWith('image/'),
  )
  if (!files.length) return
  event.preventDefault()
  const { start, end } = currentSelection()
  cursor.start = start
  cursor.end = end
  uploadFiles(files)
}

function onDrop(event) {
  const files = Array.from(event.dataTransfer?.files || []).filter((file) =>
    file.type?.startsWith('image/'),
  )
  if (!files.length) return
  event.preventDefault()
  const textarea = textareaRef.value
  if (textarea) {
    cursor.start = textarea.selectionStart
    cursor.end = textarea.selectionEnd
  }
  uploadFiles(files)
}
</script>

<template>
  <div class="markdown-editor" :class="{ 'is-uploading': uploading }">
    <div class="markdown-editor-head">
      <div class="markdown-tabs" role="tablist" aria-label="描述编辑方式">
        <button
          type="button"
          class="markdown-tab"
          :class="{ active: mode === 'edit' }"
          role="tab"
          :aria-selected="mode === 'edit'"
          @click="setMode('edit')"
        >
          编辑
        </button>
        <button
          type="button"
          class="markdown-tab"
          :class="{ active: mode === 'preview' }"
          role="tab"
          :aria-selected="mode === 'preview'"
          @click="setMode('preview')"
        >
          预览
        </button>
      </div>
      <span v-if="uploading" class="markdown-uploading">正在上传图片…</span>
    </div>

    <template v-if="mode === 'edit'">
      <div class="markdown-toolbar" role="toolbar" aria-label="Markdown 格式工具">
        <button type="button" class="markdown-tool" title="二级标题" @click="prefixLines('## ')">H2</button>
        <button type="button" class="markdown-tool" title="粗体" @click="wrapSelection('**', '**', '粗体')">粗体</button>
        <button type="button" class="markdown-tool" title="无序列表" @click="prefixLines('- ')">列表</button>
        <button type="button" class="markdown-tool" title="引用" @click="prefixLines('> ')">引用</button>
        <button type="button" class="markdown-tool" title="代码块" @click="insertCode">代码</button>
        <button type="button" class="markdown-tool" title="链接" @click="insertLink">链接</button>
        <el-button
          text
          size="small"
          class="markdown-image-btn"
          :icon="Picture"
          :loading="uploading"
          @click="openFilePicker"
        >
          图片
        </el-button>
        <input
          ref="fileInputRef"
          type="file"
          class="markdown-file-input"
          accept="image/png,image/jpeg,image/gif,image/webp"
          multiple
          @change="onFileChange"
        />
      </div>
      <textarea
        ref="textareaRef"
        class="markdown-input"
        :value="modelValue"
        :placeholder="placeholder"
        :style="{ minHeight: `${minHeight}px` }"
        spellcheck="false"
        @input="onInput"
        @paste="onPaste"
        @dragover.prevent
        @drop="onDrop"
        @click="rememberCursor"
        @keyup="rememberCursor"
        @select="rememberCursor"
        @blur="rememberCursor"
      ></textarea>
      <div class="markdown-editor-foot">
        支持 Markdown · 可粘贴或拖入图片，单张不超过 8MB
      </div>
    </template>

    <div
      v-else
      class="markdown-preview"
      :style="{ minHeight: `${minHeight}px` }"
    >
      <MarkdownView :source="modelValue" empty-text="还没有内容，切回“编辑”开始写。" />
    </div>
  </div>
</template>
