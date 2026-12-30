<script setup>
import { computed, ref } from 'vue'
import {
  HISTORY_EVENT_MAP,
  HISTORY_EVENT_TYPES,
  HISTORY_ROLE_LABELS,
  eventColor,
  findPriority,
  findStatus,
  findType,
  formatDateHeading,
  formatTimeOnly,
  localDateKey,
} from '../constants'

const props = defineProps({
  events: { type: Array, default: () => [] },
})

const emit = defineEmits(['open'])

const activeType = ref('all')

const counts = computed(() => {
  const result = { all: props.events.length }
  for (const event of props.events) {
    result[event.type] = (result[event.type] || 0) + 1
  }
  return result
})

const filteredEvents = computed(() =>
  activeType.value === 'all'
    ? props.events
    : props.events.filter((event) => event.type === activeType.value),
)

function eventInfo(type) {
  return HISTORY_EVENT_MAP[type] || { label: type, color: '#94a3b8' }
}

function roleLabel(role) {
  return HISTORY_ROLE_LABELS[role] || '需求'
}

function parseChanges(description) {
  const raw = String(description || '').trim()
  if (!raw) return []
  const changes = []
  for (const part of raw.split('；')) {
    const text = part.trim()
    if (!text) continue
    const match = text.match(/^(重要级|优先级|状态|类型)[：:]\s*(.+?)\s*→\s*(.+)$/)
    if (!match) {
      changes.push({ kind: 'text', text })
      continue
    }
    const field = match[1]
    const beforeToken = match[2].trim()
    const afterToken = match[3].trim()
    if (field === '重要级' || field === '优先级') {
      const before = findPriority(beforeToken)
      const after = findPriority(afterToken)
      changes.push(
        before && after
          ? { kind: 'priority', label: '重要级', before, after }
          : { kind: 'text', text },
      )
    } else if (field === '状态') {
      const before = findStatus(beforeToken)
      const after = findStatus(afterToken)
      changes.push(
        before && after
          ? { kind: 'status', label: '状态', before, after }
          : { kind: 'text', text },
      )
    } else {
      const before = findType(beforeToken)
      const after = findType(afterToken)
      changes.push(
        before && after
          ? { kind: 'type', label: '类型', before, after }
          : { kind: 'text', text },
      )
    }
  }
  return changes
}

function buildDisplay(event) {
  const info = eventInfo(event.type)
  const raw = String(event.description || '').trim()

  if (event.type === 'updated') {
    const changes = parseChanges(raw)
    return {
      info,
      changes,
      created: null,
      summary: changes.length ? '' : raw,
    }
  }

  if (event.type === 'created' && raw) {
    const parts = raw.split('·').map((part) => part.trim()).filter(Boolean)
    if (parts.length === 3) {
      const typeItem = findType(parts[0])
      const priorityItem = findPriority(parts[1])
      const statusItem = findStatus(parts[2])
      if (typeItem && priorityItem && statusItem) {
        return {
          info,
          changes: [],
          created: { typeItem, priorityItem, statusItem },
          summary: '',
        }
      }
    }
  }

  return { info, changes: [], created: null, summary: raw }
}

const groups = computed(() => {
  const result = []
  const byDate = new Map()
  for (const event of filteredEvents.value) {
    const enriched = {
      ...event,
      display: buildDisplay(event),
    }
    const key = localDateKey(event.created_at)
    if (!byDate.has(key)) {
      const group = {
        key,
        label: formatDateHeading(event.created_at),
        events: [],
      }
      byDate.set(key, group)
      result.push(group)
    }
    byDate.get(key).events.push(enriched)
  }
  return result
})

function openParticipant(participant) {
  if (participant.exists) emit('open', participant.id)
}
</script>

<template>
  <div class="history-view">
    <div class="history-intro">
      <div>
        <h2>提交时间线</h2>
        <p>记录、更新、里程碑、完成、合并、解除合并和删除都会留在这里。</p>
      </div>
      <div class="history-total">
        <b>{{ events.length }}</b>
        <span>条变更</span>
      </div>
    </div>

    <div class="history-filters">
      <button
        v-for="filter in HISTORY_EVENT_TYPES"
        :key="filter.value"
        type="button"
        class="history-filter"
        :class="{ active: activeType === filter.value }"
        :data-history-filter="filter.value"
        @click="activeType = filter.value"
      >
        <span class="history-filter-dot" :style="{ background: filter.color }"></span>
        <span>{{ filter.label }}</span>
        <span class="history-filter-count">{{ counts[filter.value] || 0 }}</span>
      </button>
    </div>

    <div v-if="!filteredEvents.length" class="history-empty">
      <div class="history-empty-mark">∅</div>
      <h3>{{ events.length ? '没有符合条件的历史记录' : '还没有历史记录' }}</h3>
      <p>
        {{
          events.length
            ? '换一个事件类型看看。'
            : '新建、修改、合并或删除需求后，时间线会自动出现。'
        }}
      </p>
    </div>

    <div v-else class="history-timeline">
      <section v-for="group in groups" :key="group.key" class="history-day">
        <div class="history-day-label">{{ group.label }}</div>
        <div class="history-events">
          <article
            v-for="event in group.events"
            :key="event.id"
            class="history-event"
            :data-event-type="event.type"
            :style="{ '--event-color': eventColor(event.type) }"
          >
            <div class="history-rail">
              <span class="history-node"></span>
            </div>
            <div class="history-card">
              <div class="history-kind">
                <span class="history-kind-label">{{ event.display.info.label }}</span>
              </div>

              <div class="history-main">
                <div v-if="event.participants.length" class="history-participants">
                  <component
                    :is="participant.exists ? 'button' : 'span'"
                    v-for="participant in event.participants"
                    :key="`${participant.role}-${participant.id}`"
                    class="participant-chip"
                    :class="[
                      participant.role,
                      { clickable: participant.exists, deleted: !participant.exists },
                    ]"
                    :type="participant.exists ? 'button' : undefined"
                    :title="participant.exists ? '查看需求详情' : '该需求已删除'"
                    @click="openParticipant(participant)"
                  >
                    <span class="participant-role">{{ roleLabel(participant.role) }}</span>
                    <span class="participant-name">#{{ participant.id }} {{ participant.title }}</span>
                    <span v-if="!participant.exists" class="participant-deleted">已删除</span>
                  </component>
                </div>

                <div v-if="event.display.changes.length" class="history-change-list">
                  <template
                    v-for="(change, index) in event.display.changes"
                    :key="index"
                  >
                    <span
                      v-if="change.kind === 'priority'"
                      class="history-change is-priority"
                    >
                      <span class="history-change-label">{{ change.label }}</span>
                      <span class="priority-badge" :class="`priority-${change.before.value}`">
                        {{ change.before.value }} {{ change.before.label }}
                      </span>
                      <span class="history-change-arrow">→</span>
                      <span class="priority-badge" :class="`priority-${change.after.value}`">
                        {{ change.after.value }} {{ change.after.label }}
                      </span>
                    </span>
                    <span
                      v-else-if="change.kind === 'status'"
                      class="history-change is-status"
                    >
                      <span class="history-change-label">{{ change.label }}</span>
                      <span class="history-status-pill">
                        <span
                          class="status-dot"
                          :style="{ background: change.before.color }"
                        ></span>
                        {{ change.before.label }}
                      </span>
                      <span class="history-change-arrow">→</span>
                      <span class="history-status-pill">
                        <span
                          class="status-dot"
                          :style="{ background: change.after.color }"
                        ></span>
                        {{ change.after.label }}
                      </span>
                    </span>
                    <span
                      v-else-if="change.kind === 'type'"
                      class="history-change is-type"
                    >
                      <span class="history-change-label">{{ change.label }}</span>
                      <span class="type-chip">{{ change.before.label }}</span>
                      <span class="history-change-arrow">→</span>
                      <span class="type-chip">{{ change.after.label }}</span>
                    </span>
                    <span v-else class="history-change is-text">
                      {{ change.text }}
                    </span>
                  </template>
                </div>

                <div v-else-if="event.display.created" class="history-created-meta">
                  <span class="type-chip">{{ event.display.created.typeItem.label }}</span>
                  <span
                    class="priority-badge"
                    :class="`priority-${event.display.created.priorityItem.value}`"
                  >
                    {{ event.display.created.priorityItem.value }}
                    {{ event.display.created.priorityItem.label }}
                  </span>
                  <span class="history-status-pill">
                    <span
                      class="status-dot"
                      :style="{ background: event.display.created.statusItem.color }"
                    ></span>
                    {{ event.display.created.statusItem.label }}
                  </span>
                </div>

                <div v-if="event.display.summary" class="history-summary">
                  {{ event.display.summary }}
                </div>
              </div>

              <div class="history-meta">
                <span class="history-meta-top">
                  <time class="history-time">{{ formatTimeOnly(event.created_at) }}</time>
                  <code class="history-hash" title="事件指纹">{{ event.hash }}</code>
                </span>
                <span class="history-actor">操作人 {{ event.actor || '本机用户' }}</span>
              </div>
            </div>
          </article>
        </div>
      </section>
    </div>
  </div>
</template>
