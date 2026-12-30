<script setup>
import { Delete, View } from '@element-plus/icons-vue'
import {
  ACTIVE_STATUSES,
  formatShortDate,
  plainTextFromMarkdown,
  priorityLabel,
  truncate,
  typeLabel,
} from '../constants'

defineProps({
  items: { type: Array, default: () => [] },
  selectedIds: { type: Array, default: () => [] },
})

const emit = defineEmits(['open', 'delete', 'select', 'status-change'])

function rowClassName({ row }) {
  if (row.status === 'merged') return 'merged-row'
  if (row.status === 'done') return 'completed-row'
  return ''
}
</script>

<template>
  <div class="list-wrap">
    <el-table
      :data="items"
      row-key="id"
      class="req-table"
      :row-class-name="rowClassName"
      empty-text=" "
    >
      <el-table-column width="46">
        <template #default="{ row }">
          <el-checkbox
            :model-value="selectedIds.includes(row.id)"
            :disabled="row.status === 'merged' || row.status === 'done'"
            @change="(checked) => emit('select', row.id, checked)"
            @click.stop
          />
        </template>
      </el-table-column>
      <el-table-column label="编号" width="66">
        <template #default="{ row }">
          <span class="req-id">#{{ row.id }}</span>
        </template>
      </el-table-column>
      <el-table-column label="需求" min-width="280">
        <template #default="{ row }">
          <button class="req-title-link" type="button" :title="row.title" @click="emit('open', row.id)">
            {{ row.title }}
          </button>
          <div v-if="row.description" class="req-desc">{{ truncate(plainTextFromMarkdown(row.description), 76) }}</div>
          <div v-if="row.merged_into_id" class="merged-link">
            已合并到 #{{ row.merged_into_id }} {{ row.merged_into_title }}
          </div>
        </template>
      </el-table-column>
      <el-table-column label="类型" width="82">
        <template #default="{ row }">
          <span class="type-chip">{{ typeLabel(row.type) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="重要级" width="112">
        <template #default="{ row }">
          <span class="priority-badge" :class="`priority-${row.priority}`">
            {{ row.priority }} {{ priorityLabel(row.priority) }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="132">
        <template #default="{ row }">
          <el-select
            v-if="row.status !== 'merged' && row.status !== 'done'"
            :model-value="row.status"
            size="small"
            class="list-status-select"
            @change="(value) => emit('status-change', row.id, value)"
            @click.stop
          >
            <el-option
              v-for="status in ACTIVE_STATUSES"
              :key="status.value"
              :label="status.label"
              :value="status.value"
            >
              <span class="status-option">
                <span class="status-dot" :style="{ background: status.color }"></span>
                {{ status.label }}
              </span>
            </el-option>
          </el-select>
          <span v-else-if="row.status === 'done'" class="done-badge">已完成</span>
          <span v-else class="merged-badge">已合并</span>
        </template>
      </el-table-column>
      <el-table-column label="合并" width="94">
        <template #default="{ row }">
          <el-tooltip
            v-if="row.merged_source_count > 0"
            :content="`包含 ${row.merged_source_count} 条合并来源`"
            placement="top"
          >
            <span class="merge-count">含 {{ row.merged_source_count }} 条</span>
          </el-tooltip>
          <span v-else class="cell-muted">—</span>
        </template>
      </el-table-column>
      <el-table-column label="更新时间" width="118">
        <template #default="{ row }">
          <span class="cell-muted">{{ formatShortDate(row.updated_at) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="138" fixed="right">
        <template #default="{ row }">
          <el-button text size="small" :icon="View" @click="emit('open', row.id)">查看</el-button>
          <el-button
            text
            size="small"
            type="danger"
            :icon="Delete"
            aria-label="删除需求"
            @click="emit('delete', row)"
          />
        </template>
      </el-table-column>
      <template #empty>
        <el-empty description="没有符合条件的需求" :image-size="82" />
      </template>
    </el-table>
  </div>
</template>
