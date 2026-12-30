<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowRight,
  CircleCheck,
  Close,
  Connection,
  Delete,
  RefreshLeft,
} from '@element-plus/icons-vue'
import { api } from '../api'
import {
  ACTIVE_STATUSES,
  PRIORITIES,
  TYPES,
  formatDateTime,
  priorityLabel,
  statusLabel,
  typeLabel,
} from '../constants'
import MarkdownEditor from './MarkdownEditor.vue'
import MarkdownView from './MarkdownView.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  requirementId: { type: [Number, String], default: null },
})

const emit = defineEmits(['update:modelValue', 'changed', 'deleted', 'merge'])

const activeId = ref(null)
const detail = ref(null)
const loading = ref(false)
const saving = ref(false)
const unmergingId = ref(null)
const drawerBody = ref(null)
const form = reactive({
  title: '',
  description: '',
  type: 'feature',
  priority: 'P2',
  status: 'inbox',
})

const nextDialogVisible = ref(false)
const editingMilestoneId = ref(null)
const milestoneTitle = ref('')
const milestoneContent = ref('')
const milestoneSaving = ref(false)

const completeDialogVisible = ref(false)
const completionNote = ref('')
const completing = ref(false)
const reopening = ref(false)

const isMerged = computed(() => detail.value?.merged_into_id != null)
const isDone = computed(() => detail.value?.status === 'done')
const isReadOnly = computed(() => isMerged.value || isDone.value)
const mergedSources = computed(() => detail.value?.merged_sources || [])
const milestones = computed(() => detail.value?.milestones || [])
const activities = computed(() => detail.value?.activities || [])

function statusForForm(data) {
  if (data.status === 'merged') return data.pre_merge_status || 'planned'
  if (data.status === 'done') return data.pre_complete_status || 'planned'
  return data.status
}

function applyDetail(data) {
  detail.value = data
  form.title = data.title
  form.description = data.description || ''
  form.type = data.type
  form.priority = data.priority
  form.status = statusForForm(data)
}

const isDirty = computed(() => {
  const data = detail.value
  if (!data) return false
  return (
    form.title !== data.title ||
    form.description !== (data.description || '') ||
    form.type !== data.type ||
    form.priority !== data.priority ||
    form.status !== statusForForm(data)
  )
})

async function load(id) {
  if (!id) return
  activeId.value = Number(id)
  loading.value = true
  try {
    const data = await api.getRequirement(id)
    applyDetail(data)
  } catch (error) {
    ElMessage.error(error.message)
    if (!detail.value) close()
  } finally {
    loading.value = false
  }
}

watch(
  () => props.modelValue,
  (visible) => {
    if (visible && props.requirementId) {
      load(props.requirementId)
    }
    if (!visible) {
      nextDialogVisible.value = false
      completeDialogVisible.value = false
    }
  },
)

watch(
  () => props.requirementId,
  (id) => {
    if (props.modelValue && id && Number(id) !== activeId.value) load(id)
  },
)

function close() {
  emit('update:modelValue', false)
}

async function persistForm({ silent = false } = {}) {
  if (isReadOnly.value) return !isDirty.value
  if (saving.value) return false
  if (!form.title.trim()) {
    ElMessage.warning('需求标题不能为空')
    return false
  }
  saving.value = true
  try {
    const updated = await api.updateRequirement(activeId.value, {
      title: form.title.trim(),
      description: form.description.trim(),
      type: form.type,
      priority: form.priority,
      status: form.status,
    })
    applyDetail(updated)
    if (!silent) ElMessage.success('需求已保存')
    emit('changed')
    return true
  } catch (error) {
    ElMessage.error(error.message)
    return false
  } finally {
    saving.value = false
  }
}

async function ensureSaved() {
  if (!isDirty.value) return true
  return persistForm({ silent: true })
}

async function save() {
  await persistForm()
}

async function requestMerge() {
  if (!detail.value || isReadOnly.value) return
  if (!(await ensureSaved())) return
  emit('merge', detail.value.id)
}

async function unmerge(id) {
  if (unmergingId.value) return
  unmergingId.value = Number(id)
  try {
    const updated = await api.unmergeRequirement(id)
    if (Number(id) === Number(activeId.value)) {
      applyDetail(updated)
    } else {
      await load(activeId.value)
    }
    ElMessage.success('已解除合并')
    emit('changed')
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    unmergingId.value = null
  }
}

async function scrollDrawerTop() {
  await nextTick()
  if (drawerBody.value) drawerBody.value.scrollTop = 0
}

async function openCompleteDialog() {
  if (!detail.value || isReadOnly.value) return
  if (!(await ensureSaved())) return
  completionNote.value = ''
  completeDialogVisible.value = true
}

async function submitComplete() {
  if (completing.value) return
  if (!completionNote.value.trim()) {
    ElMessage.warning('请填写完成情况')
    return
  }
  completing.value = true
  try {
    const updated = await api.completeRequirement(activeId.value, {
      note: completionNote.value,
    })
    applyDetail(updated)
    completeDialogVisible.value = false
    await scrollDrawerTop()
    ElMessage.success('需求已完成并归档，可在列表的“已完成”中查看')
    emit('changed')
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    completing.value = false
  }
}

async function reopenRequirement() {
  if (reopening.value || !isDone.value) return
  try {
    await ElMessageBox.confirm(
      '重新打开后，需求会恢复到完成前的状态；完成记录会保留在历史时间线中。确定吗？',
      '重新打开需求',
      {
        type: 'warning',
        confirmButtonText: '重新打开',
        cancelButtonText: '取消',
      },
    )
  } catch (action) {
    if (action === 'cancel' || action === 'close') return
  }
  reopening.value = true
  try {
    const updated = await api.reopenRequirement(activeId.value)
    applyDetail(updated)
    await scrollDrawerTop()
    ElMessage.success('需求已重新打开')
    emit('changed')
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    reopening.value = false
  }
}

async function openNextStep() {
  if (!detail.value || isReadOnly.value) return
  if (!(await ensureSaved())) return
  editingMilestoneId.value = null
  milestoneTitle.value = ''
  milestoneContent.value = ''
  nextDialogVisible.value = true
}

function editMilestone(milestone) {
  if (isReadOnly.value) return
  editingMilestoneId.value = milestone.id
  milestoneTitle.value = milestone.title || ''
  milestoneContent.value = milestone.content || ''
  nextDialogVisible.value = true
}

async function submitMilestone() {
  if (milestoneSaving.value) return
  if (!milestoneContent.value.trim()) {
    ElMessage.warning('请填写这一步的记录')
    return
  }
  milestoneSaving.value = true
  const preserveForm = isDirty.value
  const wasEditing = Boolean(editingMilestoneId.value)
  try {
    const payload = {
      title: milestoneTitle.value.trim(),
      content: milestoneContent.value,
    }
    const updated = wasEditing
      ? await api.updateMilestone(editingMilestoneId.value, payload)
      : await api.addMilestone(activeId.value, payload)
    if (preserveForm) detail.value = updated
    else applyDetail(updated)
    nextDialogVisible.value = false
    ElMessage.success(wasEditing ? '下一步记录已更新' : '下一步已记录')
    emit('changed')
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    milestoneSaving.value = false
  }
}

async function deleteMilestone(milestone) {
  if (isReadOnly.value) return
  const step = milestones.value.findIndex((item) => item.id === milestone.id) + 1
  try {
    await ElMessageBox.confirm(
      `确定删除第 ${step} 步「${milestone.title || '下一步记录'}」吗？`,
      '删除下一步记录',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        confirmButtonClass: 'el-button--danger',
      },
    )
  } catch (action) {
    if (action === 'cancel' || action === 'close') return
  }
  const preserveForm = isDirty.value
  try {
    const updated = await api.deleteMilestone(milestone.id)
    if (preserveForm) detail.value = updated
    else applyDetail(updated)
    ElMessage.success('下一步记录已删除')
    emit('changed')
  } catch (error) {
    ElMessage.error(error.message)
  }
}

async function removeCurrent() {
  if (!detail.value) return
  let message = `确定删除需求 #${detail.value.id}「${detail.value.title}」吗？删除后无法恢复。`
  if (mergedSources.value.length) {
    message += ` 它包含 ${mergedSources.value.length} 条合并来源，删除后这些来源会恢复为独立需求。`
  }
  if (isDone.value) {
    message += ' 该需求已完成，完成记录和下一步记录也会一并删除。'
  }
  try {
    await ElMessageBox.confirm(message, '删除需求', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      confirmButtonClass: 'el-button--danger',
    })
  } catch (action) {
    if (action === 'cancel' || action === 'close') return
  }
  try {
    const id = detail.value.id
    await api.deleteRequirement(id)
    ElMessage.success('需求已删除')
    emit('deleted', id)
    emit('changed')
    close()
  } catch (error) {
    ElMessage.error(error.message)
  }
}

function openLinked(id) {
  if (id && Number(id) !== activeId.value) load(id)
}
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    size="600px"
    :with-header="false"
    :close-on-click-modal="true"
    class="req-drawer"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-loading="loading" class="drawer-inner">
      <template v-if="detail">
        <header class="drawer-head">
          <div class="drawer-head-main">
            <div class="drawer-eyebrow">
              <span class="req-id">需求 #{{ detail.id }}</span>
              <span class="type-chip">{{ typeLabel(detail.type) }}</span>
              <span class="priority-badge" :class="`priority-${detail.priority}`">
                {{ detail.priority }} {{ priorityLabel(detail.priority) }}
              </span>
              <span v-if="isDone" class="done-badge">已完成</span>
            </div>
            <h2>{{ detail.title }}</h2>
            <div class="drawer-sub">
              创建于 {{ formatDateTime(detail.created_at) }} · 更新于 {{ formatDateTime(detail.updated_at) }}
            </div>
          </div>
          <div class="drawer-head-actions">
            <el-button
              v-if="!isReadOnly"
              size="small"
              :icon="Connection"
              @click="requestMerge"
            >
              合并需求
            </el-button>
            <el-button
              v-if="isDone"
              size="small"
              :icon="RefreshLeft"
              :loading="reopening"
              @click="reopenRequirement"
            >
              重新打开
            </el-button>
            <el-button text circle aria-label="关闭" @click="close">
              <el-icon :size="18"><Close /></el-icon>
            </el-button>
          </div>
        </header>

        <div v-if="!isReadOnly" class="drawer-action-bar">
          <el-button
            type="primary"
            :icon="ArrowRight"
            :loading="saving"
            @click="openNextStep"
          >
            下一步
          </el-button>
          <el-button
            class="complete-action"
            :icon="CircleCheck"
            @click="openCompleteDialog"
          >
            完成需求
          </el-button>
          <span class="drawer-action-hint">记录下一步，不会结束需求</span>
        </div>

        <div ref="drawerBody" class="drawer-body">
          <section v-if="isDone" class="drawer-section completion-record">
            <div class="section-head completion-record-head">
              <div class="section-title">完成记录</div>
              <span class="completion-time">{{ formatDateTime(detail.completed_at) }}</span>
            </div>
            <div v-if="detail.completed_by" class="completion-by">
              由 {{ detail.completed_by }} 标记完成
            </div>
            <MarkdownView
              :source="detail.completion_note"
              empty-text="没有填写完成情况"
            />
          </section>

          <div v-if="isMerged" class="merged-banner">
            <div>
              <strong>此需求已合并</strong>
              <div class="merged-banner-text">
                已合并到
                <button class="link-btn" type="button" @click="openLinked(detail.merged_into_id)">
                  #{{ detail.merged_into_id }} {{ detail.merged_into_title }}
                </button>
                ，解除合并后才能编辑。
              </div>
            </div>
            <el-button
              type="warning"
              plain
              size="small"
              :loading="unmergingId === detail.id"
              @click="unmerge(detail.id)"
            >
              解除合并
            </el-button>
          </div>

          <section class="drawer-section">
            <div class="section-head">
              <div class="section-title">需求内容</div>
              <span v-if="isReadOnly" class="section-readonly">只读</span>
            </div>
            <el-form label-position="top" @submit.prevent>
              <el-form-item label="标题">
                <el-input
                  v-model="form.title"
                  maxlength="200"
                  show-word-limit
                  :disabled="isReadOnly"
                />
              </el-form-item>
              <el-form-item label="描述">
                <MarkdownEditor
                  v-if="!isReadOnly"
                  :key="`description-${detail.id}`"
                  v-model="form.description"
                  :requirement-id="detail.id"
                  default-mode="auto"
                  :min-height="170"
                  placeholder="补充背景、目标、验收标准……支持 Markdown 和图片"
                />
                <div v-else class="readonly-markdown">
                  <MarkdownView :source="detail.description" empty-text="暂无描述" />
                </div>
              </el-form-item>
              <div class="form-grid">
                <el-form-item label="类型">
                  <el-select v-model="form.type" :disabled="isReadOnly">
                    <el-option v-for="item in TYPES" :key="item.value" :label="item.label" :value="item.value" />
                  </el-select>
                </el-form-item>
                <el-form-item label="重要级">
                  <el-select v-model="form.priority" :disabled="isReadOnly">
                    <el-option
                      v-for="item in PRIORITIES"
                      :key="item.value"
                      :label="`${item.value} ${item.label}`"
                      :value="item.value"
                    />
                  </el-select>
                </el-form-item>
                <el-form-item :label="isDone ? '完成前状态' : '状态'">
                  <el-select v-model="form.status" :disabled="isReadOnly">
                    <el-option
                      v-for="item in ACTIVE_STATUSES"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </el-select>
                </el-form-item>
              </div>
            </el-form>
          </section>

          <section class="drawer-section milestone-section">
            <div class="section-head">
              <div class="section-title">下一步 / 里程碑</div>
              <span class="section-count">{{ milestones.length }}</span>
            </div>

            <div v-if="milestones.length" class="milestone-list">
              <article
                v-for="(milestone, index) in milestones"
                :key="milestone.id"
                class="milestone-card"
              >
                <header class="milestone-head">
                  <div class="milestone-heading">
                    <span class="milestone-step">第 {{ index + 1 }} 步</span>
                    <h3 v-if="milestone.title" class="milestone-title">{{ milestone.title }}</h3>
                  </div>
                  <div class="milestone-meta">
                    <time>{{ formatDateTime(milestone.created_at) }}</time>
                    <span v-if="milestone.actor">{{ milestone.actor }}</span>
                  </div>
                </header>
                <MarkdownView :source="milestone.content" compact />
                <footer class="milestone-foot">
                  <span v-if="milestone.updated_at !== milestone.created_at" class="milestone-edited">已编辑</span>
                  <div v-if="!isReadOnly" class="milestone-actions">
                    <el-button text size="small" @click="editMilestone(milestone)">编辑</el-button>
                    <el-button text size="small" type="danger" @click="deleteMilestone(milestone)">删除</el-button>
                  </div>
                </footer>
              </article>
            </div>
            <div v-else class="milestone-empty">
              <template v-if="isReadOnly">没有记录过下一步。</template>
              <template v-else>还没有下一步记录。点上方“下一步”写下当前进展。</template>
            </div>
          </section>

          <section v-if="mergedSources.length" class="drawer-section">
            <div class="section-head">
              <div class="section-title">合并来源</div>
              <span class="section-count">{{ mergedSources.length }}</span>
            </div>
            <div class="merged-list">
              <div v-for="source in mergedSources" :key="source.id" class="merged-source">
                <div class="merged-source-main">
                  <button class="link-btn merged-source-link" type="button" @click="openLinked(source.id)">
                    <span class="req-id">#{{ source.id }}</span>
                    <span>{{ source.title }}</span>
                  </button>
                  <div class="merged-source-meta">
                    {{ typeLabel(source.type) }} · {{ priorityLabel(source.priority) }}
                    <template v-if="source.pre_merge_status">
                      · 合并前状态：{{ statusLabel(source.pre_merge_status) }}
                    </template>
                  </div>
                </div>
                <el-button
                  text
                  type="primary"
                  size="small"
                  :loading="unmergingId === source.id"
                  @click="unmerge(source.id)"
                >
                  解除合并
                </el-button>
              </div>
            </div>
          </section>

          <section class="drawer-section">
            <div class="section-title">变更记录</div>
            <el-timeline v-if="activities.length" class="activity-timeline">
              <el-timeline-item
                v-for="activity in activities"
                :key="activity.id"
                :timestamp="formatDateTime(activity.created_at)"
                placement="top"
              >
                <div class="activity-action">{{ activity.action }}</div>
                <div v-if="activity.detail" class="activity-detail">{{ activity.detail }}</div>
              </el-timeline-item>
            </el-timeline>
            <div v-else class="timeline-empty">暂无变更记录</div>
          </section>
        </div>

        <footer class="drawer-footer">
          <el-button text type="danger" :icon="Delete" @click="removeCurrent">删除需求</el-button>
          <div class="drawer-footer-actions">
            <el-button @click="close">关闭</el-button>
            <el-button v-if="!isReadOnly" type="primary" :loading="saving" @click="save">
              保存修改
            </el-button>
          </div>
        </footer>
      </template>
      <div v-else-if="!loading" class="drawer-nothing">需求不存在或已被删除</div>
    </div>
  </el-drawer>

  <el-dialog
    v-model="nextDialogVisible"
    :title="editingMilestoneId ? '编辑下一步' : '记录下一步'"
    width="660px"
    top="7vh"
    :close-on-click-modal="false"
    destroy-on-close
    class="milestone-dialog"
  >
    <el-form label-position="top" @submit.prevent>
      <el-form-item label="里程碑标题（可选）">
        <el-input
          v-model="milestoneTitle"
          maxlength="200"
          show-word-limit
          placeholder="例如：完成接口联调、通过验收"
        />
      </el-form-item>
      <el-form-item label="这一步的记录" required>
        <MarkdownEditor
          v-model="milestoneContent"
          :requirement-id="detail?.id || activeId"
          :min-height="190"
          placeholder="记录进展、结论和下一步计划……支持 Markdown 和图片"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="nextDialogVisible = false">取消</el-button>
      <el-button
        type="primary"
        :loading="milestoneSaving"
        @click="submitMilestone"
      >
        {{ editingMilestoneId ? '保存下一步' : '记录下一步' }}
      </el-button>
    </template>
  </el-dialog>

  <el-dialog
    v-model="completeDialogVisible"
    title="完成需求"
    width="660px"
    top="7vh"
    :close-on-click-modal="false"
    destroy-on-close
    class="completion-dialog"
  >
    <div class="completion-dialog-lead">
      <span class="req-id">#{{ detail?.id }}</span>
      {{ detail?.title }}
    </div>
    <p class="completion-dialog-note">
      完成后，需求会从看板和重要级列表移入“已完成”，内容变为只读。
      完成情况会保留在详情和历史时间线中。需要继续处理时，可以重新打开。
    </p>
    <el-form label-position="top" @submit.prevent>
      <el-form-item label="完成情况" required>
        <MarkdownEditor
          v-model="completionNote"
          :requirement-id="detail?.id || activeId"
          :min-height="190"
          placeholder="记录完成内容、验证结果、遗留事项……支持 Markdown 和图片"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="completeDialogVisible = false">取消</el-button>
      <el-button
        class="complete-action"
        :icon="CircleCheck"
        :loading="completing"
        @click="submitComplete"
      >
        完成并归档
      </el-button>
    </template>
  </el-dialog>
</template>
