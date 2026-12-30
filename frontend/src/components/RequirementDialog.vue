<script setup>
import { nextTick, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '../api'
import { ACTIVE_STATUSES, PRIORITIES, TYPES } from '../constants'
import MarkdownEditor from './MarkdownEditor.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  systemId: { type: [Number, String], default: null },
  defaultStatus: { type: String, default: 'inbox' },
  requirement: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'saved'])

const titleInput = ref(null)
const submitting = ref(false)
const form = reactive({
  title: '',
  description: '',
  type: 'feature',
  priority: 'P2',
  status: 'inbox',
})

function resetForm() {
  const requirement = props.requirement
  form.title = requirement?.title || ''
  form.description = requirement?.description || ''
  form.type = requirement?.type || 'feature'
  form.priority = requirement?.priority || 'P2'
  form.status = requirement?.status && requirement.status !== 'merged'
    ? requirement.status
    : ACTIVE_STATUSES.some((item) => item.value === props.defaultStatus)
      ? props.defaultStatus
      : 'inbox'
}

watch(
  () => props.modelValue,
  (visible) => {
    if (visible) {
      resetForm()
      nextTick(() => titleInput.value?.focus())
    }
  },
)

function close() {
  emit('update:modelValue', false)
}

async function submit() {
  if (submitting.value) return
  const title = form.title.trim()
  if (!title) {
    ElMessage.warning('请填写需求标题')
    titleInput.value?.focus()
    return
  }
  submitting.value = true
  try {
    const payload = {
      title,
      description: form.description.trim(),
      type: form.type,
      priority: form.priority,
      status: form.status,
    }
    const saved = props.requirement
      ? await api.updateRequirement(props.requirement.id, payload)
      : await api.createRequirement({ ...payload, system_id: props.systemId })
    ElMessage.success(props.requirement ? '需求已更新' : '需求已记录')
    emit('saved', saved)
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
    :title="requirement ? '编辑需求' : '新建需求'"
    width="640px"
    top="8vh"
    :close-on-click-modal="false"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <el-form label-position="top" class="req-form" @submit.prevent>
      <el-form-item label="需求标题" required>
        <el-input
          ref="titleInput"
          v-model="form.title"
          maxlength="200"
          show-word-limit
          placeholder="一句话说清楚要做什么或要解决什么问题"
          @keyup.ctrl.enter="submit"
        />
      </el-form-item>
      <el-form-item label="需求描述">
        <MarkdownEditor
          v-model="form.description"
          :requirement-id="requirement?.id ?? null"
          :min-height="168"
          placeholder="背景、期望结果、验收方式、相关链接……支持 Markdown 和图片"
        />
      </el-form-item>
      <div class="form-grid">
        <el-form-item label="类型">
          <el-select v-model="form.type">
            <el-option v-for="item in TYPES" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="重要级">
          <el-select v-model="form.priority">
            <el-option
              v-for="item in PRIORITIES"
              :key="item.value"
              :label="`${item.value} ${item.label}`"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="初始状态">
          <el-select v-model="form.status">
            <el-option
              v-for="item in ACTIVE_STATUSES"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
      </div>
      <div class="form-hint">Ctrl + Enter 快速保存</div>
    </el-form>
    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="submit">
        {{ requirement ? '保存修改' : '记录需求' }}
      </el-button>
    </template>
  </el-dialog>
</template>
