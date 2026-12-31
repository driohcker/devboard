export const ACTIVE_STATUSES = [
  { value: 'inbox', label: '待评估', color: '#7a7f86' },
  { value: 'planned', label: '待处理', color: '#516996' },
  { value: 'doing', label: '进行中', color: '#b87328' },
  { value: 'review', label: '待验证', color: '#7a5bb5' },
  { value: 'paused', label: '已搁置', color: '#9a9388' },
]

export const DONE_STATUS = { value: 'done', label: '已完成', color: '#16a34a' }
export const MERGED_STATUS = { value: 'merged', label: '已合并', color: '#8a8f95' }
export const ALL_STATUSES = [...ACTIVE_STATUSES, DONE_STATUS, MERGED_STATUS]
export const LIST_STATUSES = [...ACTIVE_STATUSES, DONE_STATUS, MERGED_STATUS]
export const STATUS_MAP = Object.fromEntries(ALL_STATUSES.map((item) => [item.value, item]))

export const PRIORITIES = [
  { value: 'P0', label: '紧急' },
  { value: 'P1', label: '高' },
  { value: 'P2', label: '中' },
  { value: 'P3', label: '低' },
]
export const PRIORITY_MAP = Object.fromEntries(PRIORITIES.map((item) => [item.value, item]))

export const TYPES = [
  { value: 'feature', label: '功能' },
  { value: 'bug', label: '缺陷' },
  { value: 'improvement', label: '优化' },
  { value: 'research', label: '调研' },
  { value: 'testing', label: '测试' },
  { value: 'deployment', label: '部署' },
  { value: 'security', label: '安全' },
  { value: 'docs', label: '文档' },
  { value: 'other', label: '其他' },
]
export const TYPE_MAP = Object.fromEntries(TYPES.map((item) => [item.value, item]))

export const HISTORY_EVENT_TYPES = [
  { value: 'all', label: '全部', color: '#7a7f86' },
  { value: 'created', label: '记录', color: '#287a5a' },
  { value: 'updated', label: '更新', color: '#2f55d4' },
  { value: 'milestone', label: '里程碑', color: '#0e7490' },
  { value: 'completed', label: '完成', color: '#16a34a' },
  { value: 'reopened', label: '重新打开', color: '#b45309' },
  { value: 'merged', label: '合并', color: '#7a5bb5' },
  { value: 'unmerged', label: '解除合并', color: '#b87328' },
  { value: 'deleted', label: '删除', color: '#6f746e' },
]
export const HISTORY_EVENT_MAP = Object.fromEntries(
  HISTORY_EVENT_TYPES.map((item) => [item.value, item]),
)
export const HISTORY_ROLE_LABELS = {
  subject: '需求',
  target: '主需求',
  source: '并入',
  former_target: '原主需求',
}

export const SYSTEM_COLORS = [
  '#2f55d4',
  '#7a5bb5',
  '#2f7d9c',
  '#287a5a',
  '#b06a2c',
  '#b2547a',
  '#5b6b8c',
  '#3f7a77',
]

export function systemColor(id) {
  const index = Math.max(0, Number(id) - 1) % SYSTEM_COLORS.length
  return SYSTEM_COLORS[index]
}

export function statusLabel(value) {
  return STATUS_MAP[value]?.label || value
}

export function priorityLabel(value) {
  return PRIORITY_MAP[value]?.label || value
}

export function typeLabel(value) {
  return TYPE_MAP[value]?.label || value
}

function tokenText(token) {
  return String(token ?? '').trim()
}

export function findPriority(token) {
  const text = tokenText(token)
  return (
    PRIORITIES.find(
      (item) =>
        item.value === text || item.label === text || `${item.value} ${item.label}` === text,
    ) || null
  )
}

export function findStatus(token) {
  const text = tokenText(token)
  return (
    ALL_STATUSES.find(
      (item) =>
        item.value === text || item.label === text || `${item.value} ${item.label}` === text,
    ) || null
  )
}

export function findType(token) {
  const text = tokenText(token)
  return TYPES.find((item) => item.value === text || item.label === text) || null
}

export function eventColor(value) {
  return HISTORY_EVENT_MAP[value]?.color || '#94a3b8'
}

export const MAX_IMAGE_BYTES = 8 * 1024 * 1024

export function plainTextFromMarkdown(value) {
  if (!value) return ''
  return String(value)
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, '')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/^\s{0,3}(#{1,6}|>|[-*+]|\d+\.)\s+/gm, '')
    .replace(/<[^>]+>/g, ' ')
    .replace(/[*_~]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
}

function validDate(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

export function formatDateTime(value) {
  const date = validDate(value)
  if (!date) return ''
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
}

export function formatShortDate(value) {
  const date = validDate(value)
  if (!date) return ''
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
}

export function localDateKey(value) {
  const date = validDate(value)
  if (!date) return ''
  const pad = (part) => String(part).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function formatDateHeading(value) {
  const date = validDate(value)
  if (!date) return ''
  return date.toLocaleDateString('zh-CN', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    weekday: 'long',
  })
}

export function formatTimeOnly(value) {
  const date = validDate(value)
  if (!date) return ''
  return date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
}

export function truncate(text, length = 90) {
  if (!text) return ''
  const normalized = String(text).replace(/\s+/g, ' ').trim()
  return normalized.length > length ? `${normalized.slice(0, length)}…` : normalized
}

export function fileStamp() {
  const now = new Date()
  const pad = (value) => String(value).padStart(2, '0')
  return `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}`
}
