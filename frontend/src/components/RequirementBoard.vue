<script setup>
import { ref } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import {
  ACTIVE_STATUSES,
  formatShortDate,
  plainTextFromMarkdown,
  priorityLabel,
  truncate,
  typeLabel,
} from '../constants'

const props = defineProps({
  items: { type: Array, default: () => [] },
  selectedIds: { type: Array, default: () => [] },
})

const emit = defineEmits(['open', 'select', 'status-change', 'create'])

const draggingId = ref(null)
const draggingStatus = ref(null)
const dragOverStatus = ref(null)

function itemsFor(status) {
  return props.items.filter((item) => item.status === status)
}

function isSelected(id) {
  return props.selectedIds.includes(id)
}

function onDragStart(event, item) {
  draggingId.value = item.id
  draggingStatus.value = item.status
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', String(item.id))
  }
}

function onDragEnd() {
  draggingId.value = null
  draggingStatus.value = null
  dragOverStatus.value = null
}

function onDragOver(event, status) {
  if (!draggingId.value) return
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
  dragOverStatus.value = status
}

function onDrop(event, status) {
  event.preventDefault()
  const rawId = event.dataTransfer?.getData('text/plain')
  const id = Number(rawId) || draggingId.value
  const item = props.items.find((entry) => entry.id === id)
  const previousStatus = draggingStatus.value
  dragOverStatus.value = null
  draggingId.value = null
  draggingStatus.value = null
  if (item && id && previousStatus !== status) {
    emit('status-change', id, status)
  }
}
</script>

<template>
  <div class="board-scroll">
    <div class="board">
      <section
        v-for="status in ACTIVE_STATUSES"
        :key="status.value"
        class="board-column"
        :class="{ 'drag-over': dragOverStatus === status.value }"
        :style="{ '--status-color': status.color }"
        @dragenter.prevent="onDragOver($event, status.value)"
        @dragover="onDragOver($event, status.value)"
        @dragleave.self="dragOverStatus = null"
        @drop="onDrop($event, status.value)"
      >
        <header class="column-head">
          <div class="column-title">
            <span class="status-dot"></span>
            <span>{{ status.label }}</span>
            <span class="column-count">{{ itemsFor(status.value).length }}</span>
          </div>
          <el-tooltip :content="`在「${status.label}」中新建需求`" placement="top">
            <el-button
              text
              circle
              size="small"
              class="column-add"
              :aria-label="`在${status.label}中新建需求`"
              @click="emit('create', status.value)"
            >
              <el-icon><Plus /></el-icon>
            </el-button>
          </el-tooltip>
        </header>

        <div class="column-body">
          <article
            v-for="item in itemsFor(status.value)"
            :key="item.id"
            class="req-card"
            :class="{ selected: isSelected(item.id), dragging: draggingId === item.id }"
            role="button"
            tabindex="0"
            :aria-label="`打开需求 #${item.id} ${item.title}`"
            draggable="true"
            @dragstart="onDragStart($event, item)"
            @dragend="onDragEnd"
            @click="emit('open', item.id)"
            @keydown.enter.self="emit('open', item.id)"
            @keydown.space.prevent.self="emit('open', item.id)"
          >
            <div class="card-top">
              <el-checkbox
                :model-value="isSelected(item.id)"
                class="card-check"
                @change="(checked) => emit('select', item.id, checked)"
                @click.stop
              />
              <span class="req-id">#{{ item.id }}</span>
              <span class="priority-badge" :class="`priority-${item.priority}`">
                {{ item.priority }} {{ priorityLabel(item.priority) }}
              </span>
              <span v-if="item.merged_source_count > 0" class="merge-count">
                含 {{ item.merged_source_count }} 条合并
              </span>
            </div>
            <h3 class="card-title" :title="item.title">{{ item.title }}</h3>
            <p v-if="item.description" class="card-desc" :title="item.description">
              {{ truncate(plainTextFromMarkdown(item.description), 88) }}
            </p>
            <div class="card-meta">
              <span class="type-chip">{{ typeLabel(item.type) }}</span>
              <span class="card-time">{{ formatShortDate(item.updated_at) }}</span>
            </div>
          </article>

          <div v-if="!itemsFor(status.value).length" class="column-empty">
            暂无需求<br />
            <span>可拖拽卡片到这里</span>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
