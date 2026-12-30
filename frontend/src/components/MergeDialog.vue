<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { api } from '../api'
import { priorityLabel, statusLabel, typeLabel } from '../constants'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  items: { type: Array, default: () => [] },
  preselectedIds: { type: Array, default: () => [] },
})

const emit = defineEmits(['update:modelValue', 'merged'])

const targetId = ref(null)
const sourceIds = ref([])
const sourceQuery = ref('')
const note = ref('')
const submitting = ref(false)

watch(
  () => props.modelValue,
  (visible) => {
    if (!visible) return
    const validIds = new Set(props.items.map((item) => item.id))
    const preselected = (props.preselectedIds || []).filter((id) => validIds.has(id))
    if (preselected.length >= 2) {
      targetId.value = preselected[0]
      sourceIds.value = preselected.slice(1)
    } else if (preselected.length === 1) {
      targetId.value = preselected[0]
      sourceIds.value = []
    } else {
      targetId.value = null
      sourceIds.value = []
    }
    sourceQuery.value = ''
    note.value = ''
  },
)

watch(targetId, (id) => {
  sourceIds.value = sourceIds.value.filter((sourceId) => sourceId !== id)
})

const targetTitle = computed(
  () => props.items.find((item) => item.id === targetId.value)?.title || '',
)

const sourceCandidates = computed(() => {
  const query = sourceQuery.value.trim().toLowerCase()
  return props.items.filter((item) => {
    if (item.status === 'merged' || item.id === targetId.value) return false
    if (query && !`${item.id} ${item.title}`.toLowerCase().includes(query)) return false
    return true
  })
})

const canSubmit = computed(
  () => Boolean(targetId.value) && sourceIds.value.length >= 1 && !submitting.value,
)

function close() {
  emit('update:modelValue', false)
}

async function submit() {
  if (submitting.value) return
  if (!targetId.value) {
    ElMessage.warning('请选择保留为主需求的一条')
    return
  }
  if (!sourceIds.value.length) {
    ElMessage.warning('请至少勾选一条要并入的需求')
    return
  }
  submitting.value = true
  try {
    const ids = [targetId.value, ...sourceIds.value]
    const merged = await api.mergeRequirements({
      ids,
      target_id: targetId.value,
      note: note.value.trim(),
    })
    ElMessage.success(`已合并 ${ids.length} 条需求`)
    emit('merged', merged)
    close()
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    title="合并需求"
    width="680px"
    top="7vh"
    :close-on-click-modal="false"
    class="merge-dialog"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="合并后可在历史时间线里追溯，也可以随时解除合并"
      description="先选择保留的主需求，再勾选要并入它的需求。被合并的需求会标记为“已合并”，从看板隐藏，但内容不会丢失。"
      class="merge-alert"
    />

    <div class="merge-field">
      <div class="merge-label">
        保留哪一条作为主需求 <span class="required-mark">*</span>
      </div>
      <el-select
        v-model="targetId"
        filterable
        clearable
        placeholder="选择主需求"
        class="merge-target-select"
      >
        <el-option
          v-for="item in items"
          :key="item.id"
          :label="`#${item.id} ${item.title}`"
          :value="item.id"
        >
          <span class="merge-select-option">
            <span class="req-id">#{{ item.id }}</span>
            {{ item.title }}
          </span>
        </el-option>
      </el-select>
      <div class="merge-hint">
        主需求会保留标题、描述和当前状态，其他需求并入它。
      </div>
    </div>

    <div class="merge-sources-head">
      <div class="merge-label">
        要并入主需求的需求 <span class="required-mark">*</span>
      </div>
      <div class="merge-source-tools">
        <el-input
          v-model="sourceQuery"
          placeholder="搜索需求…"
          clearable
          :prefix-icon="Search"
          class="merge-source-search"
        />
        <span class="merge-source-count">已选 {{ sourceIds.length }} 条</span>
      </div>
    </div>

    <div class="merge-source-list">
      <el-checkbox-group v-model="sourceIds" class="merge-checkbox-group">
        <el-checkbox
          v-for="item in sourceCandidates"
          :key="item.id"
          :value="item.id"
          class="merge-source-option"
          :class="{ selected: sourceIds.includes(item.id) }"
        >
          <span class="merge-source-content">
            <span class="merge-source-title">
              <span class="req-id">#{{ item.id }}</span>
              {{ item.title }}
            </span>
            <span class="merge-source-meta">
              {{ typeLabel(item.type) }} · {{ priorityLabel(item.priority) }} ·
              {{ statusLabel(item.status) }}
              <template v-if="item.merged_source_count > 0">
                · 含 {{ item.merged_source_count }} 条合并
              </template>
            </span>
          </span>
          <span v-if="sourceIds.includes(item.id)" class="merge-source-tag">已选</span>
        </el-checkbox>
      </el-checkbox-group>
      <div v-if="!sourceCandidates.length" class="merge-empty">
        {{
          items.length < 2
            ? '当前系统至少需要两条未合并需求才能合并。'
            : sourceQuery
              ? '没有匹配的需求。'
              : '没有可并入的需求。'
        }}
      </div>
    </div>

    <div class="merge-summary">
      <template v-if="targetId && sourceIds.length">
        将 <b>{{ sourceIds.length }}</b> 条需求并入主需求
        <span class="req-id">#{{ targetId }}</span>
        {{ targetTitle }}
      </template>
      <template v-else-if="targetId">
        已选择主需求，请再勾选至少一条要并入的需求。
      </template>
      <template v-else>
        请选择一条主需求，再勾选要并入它的需求。
      </template>
    </div>

    <el-input
      v-model="note"
      type="textarea"
      :rows="2"
      maxlength="1000"
      placeholder="合并说明（可选），会记录在历史时间线中"
      class="merge-note"
    />

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" :loading="submitting" :disabled="!canSubmit" @click="submit">
        确认合并
      </el-button>
    </template>
  </el-dialog>
</template>
