<script setup>
import { computed } from 'vue'
import {
  PRIORITIES,
  STATUS_MAP,
  formatShortDate,
  plainTextFromMarkdown,
  statusLabel,
  truncate,
  typeLabel,
} from '../constants'

const props = defineProps({
  items: { type: Array, default: () => [] },
})

const emit = defineEmits(['open'])

const groups = computed(() =>
  PRIORITIES.map((priority) => ({
    ...priority,
    items: props.items
      .filter((item) => item.priority === priority.value)
      .sort(
        (first, second) =>
          new Date(second.updated_at).getTime() - new Date(first.updated_at).getTime(),
      ),
  })),
)

function statusColor(status) {
  return STATUS_MAP[status]?.color || '#8a8f95'
}
</script>

<template>
  <div class="importance-view">
    <div class="importance-intro">
      <div>
        <h2>按重要级排列</h2>
        <p>先处理更重要的需求。这里只显示尚未完成或合并的需求。</p>
      </div>
      <div class="importance-total">
        <b>{{ items.length }}</b>
        <span>条待处理</span>
      </div>
    </div>

    <div class="importance-groups">
      <section
        v-for="group in groups"
        :key="group.value"
        class="importance-group"
        :class="`importance-${group.value}`"
      >
        <header class="importance-group-head">
          <span class="importance-code">{{ group.value }}</span>
          <span class="importance-label">{{ group.label }}</span>
          <span class="importance-count">{{ group.items.length }} 条</span>
        </header>

        <div v-if="group.items.length" class="importance-items">
          <button
            v-for="item in group.items"
            :key="item.id"
            type="button"
            class="importance-item"
            @click="emit('open', item.id)"
          >
            <span class="importance-item-main">
              <span class="importance-item-title">{{ item.title }}</span>
              <span
                v-if="item.description"
                class="importance-item-desc"
              >
                {{ truncate(plainTextFromMarkdown(item.description), 86) }}
              </span>
            </span>
            <span class="importance-item-meta">
              <span class="type-chip">{{ typeLabel(item.type) }}</span>
              <span class="importance-status">
                <span
                  class="status-dot"
                  :style="{ background: statusColor(item.status) }"
                ></span>
                {{ statusLabel(item.status) }}
              </span>
              <span v-if="item.milestone_count > 0" class="importance-milestones">
                里程碑 {{ item.milestone_count }}
              </span>
              <span class="importance-updated">{{ formatShortDate(item.updated_at) }}</span>
            </span>
          </button>
        </div>
        <div v-else class="importance-empty">暂无该重要级的需求</div>
      </section>
    </div>
  </div>
</template>
