<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Clock,
  Connection,
  DocumentAdd,
  Flag,
  Grid,
  Link,
  List,
  Loading,
  Plus,
  Refresh,
  Search,
} from '@element-plus/icons-vue'
import { api } from './api'
import {
  LIST_STATUSES,
  PRIORITIES,
  TYPES,
  fileStamp,
  formatDateTime,
  statusLabel,
  systemColor,
} from './constants'
import MergeDialog from './components/MergeDialog.vue'
import HistoryTimeline from './components/HistoryTimeline.vue'
import ImportanceList from './components/ImportanceList.vue'
import RequirementBoard from './components/RequirementBoard.vue'
import RequirementDialog from './components/RequirementDialog.vue'
import RequirementDrawer from './components/RequirementDrawer.vue'
import RequirementList from './components/RequirementList.vue'
import SidebarSystems from './components/SidebarSystems.vue'

const systems = ref([])
const currentSystemId = ref(null)
const requirements = ref([])
const historyEvents = ref([])
const loadingSystems = ref(true)
const loadingRequirements = ref(false)
const loadingHistory = ref(false)
const bootError = ref('')
const stopped = ref(false)
const stopping = ref(false)

const view = ref('board')
const searchQuery = ref('')
const typeFilter = ref('')
const priorityFilter = ref('')
const statusFilter = ref('')
const includeMerged = ref(false)
const selectedIds = ref([])

const detailVisible = ref(false)
const detailId = ref(null)
const createDialogVisible = ref(false)
const createDefaultStatus = ref('inbox')
const mergeDialogVisible = ref(false)
const mergeSeedIds = ref([])
const refreshingProjectId = ref(null)
const refreshingProjectIds = new Set()

const systemDialogVisible = ref(false)
const systemDialogMode = ref('create')
const systemSubmitting = ref(false)
const systemForm = reactive({ id: null, name: '', description: '', projectUrl: '' })

const currentSystem = computed(
  () => systems.value.find((item) => item.id === currentSystemId.value) || null,
)

const currentProjectMeta = computed(() => {
  const meta = currentSystem.value?.project_meta
  return meta && typeof meta === 'object' && Object.keys(meta).length ? meta : null
})

const searchLower = computed(() => searchQuery.value.trim().toLowerCase())

const baseFiltered = computed(() => {
  return requirements.value.filter((item) => {
    if (searchLower.value) {
      const haystack = `${item.title}\n${item.description || ''}`.toLowerCase()
      if (!haystack.includes(searchLower.value)) return false
    }
    if (typeFilter.value && item.type !== typeFilter.value) return false
    if (priorityFilter.value && item.priority !== priorityFilter.value) return false
    return true
  })
})

const boardItems = computed(() =>
  baseFiltered.value.filter((item) => !['done', 'merged'].includes(item.status)),
)

const listItems = computed(() =>
  baseFiltered.value
    .filter((item) => includeMerged.value || item.status !== 'merged')
    .filter((item) => !statusFilter.value || item.status === statusFilter.value),
)

const mergeCandidates = computed(() =>
  requirements.value.filter((item) => !['done', 'merged'].includes(item.status)),
)

const importanceItems = computed(() =>
  baseFiltered.value.filter((item) => !['done', 'merged'].includes(item.status)),
)

const hasFilters = computed(
  () =>
    Boolean(searchQuery.value) ||
    Boolean(typeFilter.value) ||
    Boolean(priorityFilter.value) ||
    Boolean(statusFilter.value) ||
    includeMerged.value,
)

const currentStats = computed(() => {
  const all = requirements.value
  return {
    total: all.length,
    open: all.filter((item) => !['done', 'merged'].includes(item.status)).length,
    doing: all.filter((item) => item.status === 'doing').length,
    done: all.filter((item) => item.status === 'done').length,
    merged: all.filter((item) => item.status === 'merged').length,
  }
})

const visibleCount = computed(() => {
  if (view.value === 'board') return boardItems.value.length
  if (view.value === 'list') return listItems.value.length
  if (view.value === 'importance') return importanceItems.value.length
  return historyEvents.value.length
})

function clearSelection() {
  selectedIds.value = []
}

function pruneSelection() {
  const valid = new Set(
    requirements.value
      .filter((item) => !['done', 'merged'].includes(item.status))
      .map((item) => item.id),
  )
  selectedIds.value = selectedIds.value.filter((id) => valid.has(id))
}

async function refreshSystems(preferredId = null) {
  const data = await api.listSystems()
  systems.value = data
  if (preferredId != null && data.some((system) => system.id === preferredId)) {
    currentSystemId.value = preferredId
  } else if (!data.some((system) => system.id === currentSystemId.value)) {
    const nextId = data[0]?.id ?? null
    if (nextId !== currentSystemId.value) currentSystemId.value = nextId
    if (nextId == null) requirements.value = []
  }
}

async function loadRequirements() {
  const systemId = currentSystemId.value
  if (!systemId) {
    requirements.value = []
    return
  }
  loadingRequirements.value = true
  try {
    const items = await api.listRequirements(systemId)
    if (systemId === currentSystemId.value) {
      requirements.value = items
      pruneSelection()
    }
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    loadingRequirements.value = false
  }
}

async function loadHistory() {
  const systemId = currentSystemId.value
  if (!systemId) {
    historyEvents.value = []
    return
  }
  loadingHistory.value = true
  try {
    const events = await api.listHistory(systemId)
    if (systemId === currentSystemId.value) {
      historyEvents.value = events
    }
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    if (systemId === currentSystemId.value) loadingHistory.value = false
  }
}

async function refreshProjectMeta(id, force = false, silent = true) {
  if (!id || refreshingProjectIds.has(id)) return
  const system = systems.value.find((item) => item.id === id)
  if (!system || !system.project_url) return
  refreshingProjectIds.add(id)
  if (currentSystemId.value === id) refreshingProjectId.value = id
  try {
    const result = await api.refreshProjectMeta(id, force)
    const index = systems.value.findIndex((item) => item.id === id)
    if (index >= 0 && result?.system) systems.value.splice(index, 1, result.system)
    if (!silent) {
      if (result?.error) ElMessage.warning(result.error)
      else if (result?.fetched) ElMessage.success('项目信息已更新')
    }
  } catch (error) {
    if (!silent) ElMessage.warning(error.message)
  } finally {
    refreshingProjectIds.delete(id)
    if (refreshingProjectId.value === id) refreshingProjectId.value = null
  }
}

async function refreshAll() {
  try {
    await refreshSystems()
    await Promise.all([loadRequirements(), loadHistory()])
  } catch (error) {
    ElMessage.error(error.message)
  }
}

watch(currentSystemId, async (id) => {
  clearSelection()
  detailVisible.value = false
  detailId.value = null
  searchQuery.value = ''
  typeFilter.value = ''
  priorityFilter.value = ''
  statusFilter.value = ''
  includeMerged.value = false
  if (id) {
    await Promise.all([loadRequirements(), loadHistory()])
    const system = systems.value.find((item) => item.id === id)
    if (system?.project_url) refreshProjectMeta(id, false, true)
  } else {
    requirements.value = []
    historyEvents.value = []
  }
})

watch(view, () => clearSelection())
watch([searchQuery, typeFilter, priorityFilter, statusFilter, includeMerged], () => {
  clearSelection()
})
watch(statusFilter, (value) => {
  if (value === 'merged') includeMerged.value = true
})
watch(includeMerged, (value) => {
  if (!value && statusFilter.value === 'merged') statusFilter.value = ''
})

onMounted(async () => {
  loadingSystems.value = true
  try {
    await refreshSystems()
  } catch (error) {
    bootError.value = error.message
    ElMessage.error(error.message)
  } finally {
    loadingSystems.value = false
  }
})

function selectSystem(id) {
  if (id === currentSystemId.value) return
  currentSystemId.value = id
}

function openCreate(defaultStatus = 'inbox') {
  if (!currentSystemId.value) {
    ElMessage.warning('请先创建一个系统')
    return
  }
  createDefaultStatus.value = defaultStatus
  createDialogVisible.value = true
}

async function onRequirementSaved() {
  await refreshAll()
}

function openDetail(id) {
  detailId.value = id
  detailVisible.value = true
}

async function onDetailChanged() {
  await refreshAll()
}

function onDetailDeleted(id) {
  selectedIds.value = selectedIds.value.filter((item) => item !== id)
  if (detailId.value === id) {
    detailId.value = null
    detailVisible.value = false
  }
}

function toggleSelect(id, checked) {
  if (checked) {
    if (!selectedIds.value.includes(id)) selectedIds.value = [...selectedIds.value, id]
  } else {
    selectedIds.value = selectedIds.value.filter((item) => item !== id)
  }
}

async function changeStatus(id, status) {
  try {
    await api.updateRequirement(id, { status })
    ElMessage.success(`已移至「${statusLabel(status)}」`)
    await refreshAll()
  } catch (error) {
    ElMessage.error(error.message)
  }
}

async function deleteRequirementFromList(row) {
  try {
    await ElMessageBox.confirm(
      `确定删除需求 #${row.id}「${row.title}」吗？删除后无法恢复。`,
      '删除需求',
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
  try {
    await api.deleteRequirement(row.id)
    ElMessage.success('需求已删除')
    await refreshAll()
  } catch (error) {
    ElMessage.error(error.message)
  }
}

function openMerge(seedIds = null) {
  if (!currentSystemId.value) {
    ElMessage.warning('请先创建一个系统')
    return
  }
  if (mergeCandidates.value.length < 2) {
    ElMessage.warning('当前系统至少需要两条未完成的需求才能合并')
    return
  }
  mergeSeedIds.value = Array.isArray(seedIds)
    ? [...seedIds]
    : [...selectedIds.value]
  mergeDialogVisible.value = true
}

function openMergeFromDetail(id) {
  detailVisible.value = false
  detailId.value = null
  openMerge([id])
}

async function onMerged(target) {
  clearSelection()
  await refreshAll()
  if (target?.id) openDetail(target.id)
}

function resetFilters() {
  searchQuery.value = ''
  typeFilter.value = ''
  priorityFilter.value = ''
  statusFilter.value = ''
  includeMerged.value = false
}

function showRequirementsByCategory(category) {
  if (!currentSystemId.value) return
  view.value = 'list'
  searchQuery.value = ''
  typeFilter.value = ''
  priorityFilter.value = ''
  includeMerged.value = category === 'total' || category === 'merged'
  statusFilter.value = category === 'total' ? '' : category
  clearSelection()
}

function openCreateSystem() {
  systemDialogMode.value = 'create'
  Object.assign(systemForm, { id: null, name: '', description: '', projectUrl: '' })
  systemDialogVisible.value = true
}

function openEditSystem(system) {
  systemDialogMode.value = 'edit'
  Object.assign(systemForm, {
    id: system.id,
    name: system.name,
    description: system.description || '',
    projectUrl: system.project_url || '',
  })
  systemDialogVisible.value = true
}

async function submitSystem() {
  if (systemSubmitting.value) return
  const name = systemForm.name.trim()
  if (!name) {
    ElMessage.warning('请填写系统名称')
    return
  }
  systemSubmitting.value = true
  try {
    const payload = {
      name,
      description: systemForm.description.trim(),
      project_url: systemForm.projectUrl.trim(),
    }
    const wasCreate = systemDialogMode.value === 'create'
    const saved =
      wasCreate
        ? await api.createSystem(payload)
        : await api.updateSystem(systemForm.id, payload)
    systemDialogVisible.value = false
    await refreshSystems(saved.id)
    ElMessage.success(wasCreate ? '系统已创建' : '系统已更新')
    if (saved.project_url) refreshProjectMeta(saved.id, true, true)
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    systemSubmitting.value = false
  }
}

async function removeSystem(system) {
  try {
    await ElMessageBox.confirm(
      `删除系统「${system.name}」会同时删除其中 ${system.total_count} 条需求和全部变更记录，无法恢复。`,
      '删除系统',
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
  try {
    await api.deleteSystem(system.id)
    ElMessage.success('系统已删除')
    clearSelection()
    await refreshSystems()
  } catch (error) {
    ElMessage.error(error.message)
  }
}

async function loadDemo() {
  try {
    const demo = await api.createDemo()
    ElMessage.success('已创建示例系统，可以开始体验')
    await refreshSystems(demo.id)
  } catch (error) {
    ElMessage.error(error.message)
  }
}

async function exportData() {
  try {
    const data = await api.exportData()
    const blob = new Blob([JSON.stringify(data, null, 2)], {
      type: 'application/json;charset=utf-8',
    })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = `devboard-backup-${fileStamp()}.json`
    document.body.appendChild(anchor)
    anchor.click()
    anchor.remove()
    URL.revokeObjectURL(url)
    ElMessage.success('数据已导出')
  } catch (error) {
    ElMessage.error(error.message)
  }
}

async function exitTool() {
  if (stopping.value) return
  try {
    await ElMessageBox.confirm(
      '退出后将停止本机的 DevBoard 服务。数据已经保存在本地，下次启动可继续使用。',
      '退出 DevBoard',
      {
        type: 'info',
        confirmButtonText: '退出',
        cancelButtonText: '继续使用',
      },
    )
  } catch (action) {
    if (action === 'cancel' || action === 'close') return
  }
  stopping.value = true
  try {
    await api.shutdown()
  } catch (error) {
    // The connection can close while the server is stopping; data is already saved.
  } finally {
    stopping.value = false
    stopped.value = true
  }
}
</script>

<template>
  <div v-if="stopped" class="stopped-screen">
    <div class="stopped-card">
      <div class="brand-mark large">D</div>
      <h1>DevBoard 已停止</h1>
      <p>数据已经保存在本机。现在可以关闭这个页面，下次重新启动即可继续使用。</p>
    </div>
  </div>

  <div v-else class="app-shell">
    <SidebarSystems
      :systems="systems"
      :current-id="currentSystemId"
      @select="selectSystem"
      @create="openCreateSystem"
      @edit="openEditSystem"
      @delete="removeSystem"
      @export="exportData"
      @exit="exitTool"
    />

    <main class="workspace">
      <el-alert
        v-if="bootError"
        type="error"
        :closable="false"
        show-icon
        :title="`无法连接到 DevBoard 本地服务：${bootError}`"
        class="boot-error"
      />

      <div v-if="loadingSystems" class="loading-state">
        <el-icon class="is-loading" :size="22"><Loading /></el-icon>
        <span>正在加载…</span>
      </div>

      <section v-else-if="!systems.length" class="welcome-panel">
        <h1>把零散的想法，<br />变成清晰的需求流。</h1>
        <p class="welcome-desc">
          为不同项目建立独立的系统空间，快速记录需求、拖动状态、合并重复项。
          不需要账号，不连接任何业务系统，所有数据只保存在这台电脑上。
        </p>
        <div class="welcome-actions">
          <el-button type="primary" size="large" :icon="Plus" @click="openCreateSystem">
            新建第一个系统
          </el-button>
          <el-button size="large" :icon="DocumentAdd" @click="loadDemo">
            载入示例数据
          </el-button>
        </div>
        <div class="welcome-steps">
          <div class="welcome-step">
            <strong>按系统归档</strong>
            <small>每个系统独立的需求空间</small>
          </div>
          <div class="welcome-step">
            <strong>随手记录</strong>
            <small>标题、描述、类型、重要级</small>
          </div>
          <div class="welcome-step">
            <strong>流转与合并</strong>
            <small>看板拖拽、重复需求合并追溯</small>
          </div>
        </div>
      </section>

      <template v-else-if="currentSystem">
        <header class="workspace-header">
          <div class="header-main">
            <h1>
              <span class="title-dot" :style="{ background: systemColor(currentSystem.id) }"></span>
              {{ currentSystem.name }}
            </h1>
            <p v-if="currentSystem.description" class="system-description">
              {{ currentSystem.description }}
            </p>
            <div v-if="currentSystem.project_url" class="project-info">
              <div class="project-link-row">
                <el-icon class="project-link-icon"><Link /></el-icon>
                <span class="project-info-label">项目地址</span>
                <a
                  class="project-url"
                  :href="currentSystem.project_url"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {{ currentSystem.project_url }}
                </a>
                <el-button
                  size="small"
                  text
                  :icon="Refresh"
                  :loading="refreshingProjectId === currentSystem.id"
                  @click="refreshProjectMeta(currentSystem.id, true, false)"
                >
                  刷新
                </el-button>
              </div>
              <div v-if="currentProjectMeta" class="project-meta-row">
                <span v-if="currentProjectMeta.provider_label" class="project-chip project-chip-provider">
                  {{ currentProjectMeta.provider_label }}
                </span>
                <span v-if="currentProjectMeta.full_name" class="project-chip project-chip-repo">
                  {{ currentProjectMeta.full_name }}
                </span>
                <span v-if="currentProjectMeta.latest_update" class="project-chip">
                  <span class="chip-label">最近更新</span>
                  {{ formatDateTime(currentProjectMeta.latest_update) }}
                </span>
                <span v-if="currentProjectMeta.default_branch" class="project-chip">
                  <span class="chip-label">默认分支</span>
                  {{ currentProjectMeta.default_branch }}
                </span>
                <span v-if="currentProjectMeta.language" class="project-chip">
                  <span class="chip-label">语言</span>
                  {{ currentProjectMeta.language }}
                </span>
                <span v-if="currentProjectMeta.stars != null" class="project-chip">
                  <span class="chip-label">Star</span>
                  {{ currentProjectMeta.stars }}
                </span>
                <span v-if="currentProjectMeta.forks != null" class="project-chip">
                  <span class="chip-label">Fork</span>
                  {{ currentProjectMeta.forks }}
                </span>
                <span v-if="currentProjectMeta.open_issues != null" class="project-chip">
                  <span class="chip-label">开放 Issue</span>
                  {{ currentProjectMeta.open_issues }}
                </span>
              </div>
            </div>
            <div class="stat-row">
              <button
                type="button"
                class="stat-chip stat-button"
                title="在列表中查看全部需求"
                @click="showRequirementsByCategory('total')"
              >
                <b>{{ currentStats.total }}</b> 总需求
              </button>
              <button
                type="button"
                class="stat-chip stat-button"
                title="在列表中查看进行中的需求"
                @click="showRequirementsByCategory('doing')"
              >
                <i class="stat-dot doing"></i><b>{{ currentStats.doing }}</b> 进行中
              </button>
              <button
                type="button"
                class="stat-chip stat-button"
                title="在列表中查看已完成需求"
                @click="showRequirementsByCategory('done')"
              >
                <i class="stat-dot done"></i><b>{{ currentStats.done }}</b> 已完成
              </button>
              <button
                type="button"
                class="stat-chip stat-button"
                title="在列表中查看已合并需求"
                @click="showRequirementsByCategory('merged')"
              >
                <b>{{ currentStats.merged }}</b> 已合并
              </button>
            </div>
          </div>
          <div class="header-actions">
            <el-button :icon="Connection" @click="openMerge()">合并需求</el-button>
            <el-button type="primary" :icon="Plus" @click="openCreate()">新建需求</el-button>
          </div>
        </header>

        <section class="toolbar-panel">
          <div class="toolbar-line">
            <div class="view-switch">
              <button
                type="button"
                class="view-switch-btn"
                :class="{ active: view === 'board' }"
                @click="view = 'board'"
              >
                <el-icon><Grid /></el-icon>
                看板
              </button>
              <button
                type="button"
                class="view-switch-btn"
                :class="{ active: view === 'list' }"
                @click="view = 'list'"
              >
                <el-icon><List /></el-icon>
                列表
              </button>
              <button
                type="button"
                class="view-switch-btn"
                :class="{ active: view === 'importance' }"
                @click="view = 'importance'"
              >
                <el-icon><Flag /></el-icon>
                重要级
              </button>
              <button
                type="button"
                class="view-switch-btn"
                :class="{ active: view === 'history' }"
                @click="view = 'history'"
              >
                <el-icon><Clock /></el-icon>
                历史
              </button>
            </div>
            <div v-if="view !== 'history' && selectedIds.length" class="toolbar-right">
              <span v-if="selectedIds.length" class="selected-hint">
                已选 {{ selectedIds.length }} 条
                <button type="button" class="link-btn" @click="clearSelection">清空</button>
              </span>
            </div>
          </div>

          <div v-if="view !== 'history'" class="filter-line">
            <el-input
              v-model="searchQuery"
              placeholder="搜索标题或描述…"
              clearable
              :prefix-icon="Search"
              class="filter-search"
            />
            <el-select v-model="typeFilter" placeholder="全部类型" clearable class="filter-select">
              <el-option v-for="item in TYPES" :key="item.value" :label="item.label" :value="item.value" />
            </el-select>
            <el-select v-model="priorityFilter" placeholder="全部重要级" clearable class="filter-select">
              <el-option
                v-for="item in PRIORITIES"
                :key="item.value"
                :label="`${item.value} ${item.label}`"
                :value="item.value"
              />
            </el-select>
            <el-select
              v-if="view === 'list'"
              v-model="statusFilter"
              placeholder="全部状态"
              clearable
              class="filter-select"
            >
              <el-option
                v-for="item in LIST_STATUSES"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
            <el-switch
              v-if="view === 'list'"
              v-model="includeMerged"
              active-text="含已合并"
              class="merged-switch"
            />
            <el-button v-if="hasFilters" text :icon="Refresh" @click="resetFilters">重置</el-button>
            <span class="filter-count">{{ visibleCount }} 条</span>
          </div>
        </section>

        <section v-loading="loadingRequirements || loadingHistory" class="content-area">
          <h2 class="sr-only">
            {{
              view === 'board'
                ? '需求看板'
                : view === 'list'
                  ? '需求列表'
                  : view === 'importance'
                    ? '重要级列表'
                    : '需求历史'
            }}
          </h2>
          <RequirementBoard
            v-if="view === 'board'"
            :items="boardItems"
            :selected-ids="selectedIds"
            @open="openDetail"
            @select="toggleSelect"
            @status-change="changeStatus"
            @create="openCreate"
          />
          <RequirementList
            v-else-if="view === 'list'"
            :items="listItems"
            :selected-ids="selectedIds"
            @open="openDetail"
            @delete="deleteRequirementFromList"
            @select="toggleSelect"
            @status-change="changeStatus"
          />
          <ImportanceList
            v-else-if="view === 'importance'"
            :items="importanceItems"
            @open="openDetail"
          />
          <HistoryTimeline
            v-else-if="view === 'history'"
            :events="historyEvents"
            @open="openDetail"
          />
        </section>
      </template>

      <div v-else class="loading-state">
        <el-icon class="is-loading" :size="22"><Loading /></el-icon>
        <span>正在切换系统…</span>
      </div>
    </main>
  </div>

  <RequirementDialog
    v-model="createDialogVisible"
    :system-id="currentSystemId"
    :default-status="createDefaultStatus"
    @saved="onRequirementSaved"
  />
  <MergeDialog
    v-model="mergeDialogVisible"
    :items="mergeCandidates"
    :preselected-ids="mergeSeedIds"
    @merged="onMerged"
  />
  <RequirementDrawer
    v-model="detailVisible"
    :requirement-id="detailId"
    @changed="onDetailChanged"
    @deleted="onDetailDeleted"
    @merge="openMergeFromDetail"
  />

  <el-dialog
    v-model="systemDialogVisible"
    :title="systemDialogMode === 'create' ? '新建系统' : '编辑系统'"
    width="460px"
    :close-on-click-modal="false"
  >
    <el-form label-position="top" @submit.prevent>
      <el-form-item label="系统名称" required>
        <el-input
          v-model="systemForm.name"
          maxlength="60"
          show-word-limit
            placeholder="例如：内部工具、个人网站、开源项目"
          @keyup.ctrl.enter="submitSystem"
        />
      </el-form-item>
      <el-form-item label="简介（可选）">
        <el-input
          v-model="systemForm.description"
          type="textarea"
          :rows="3"
          maxlength="2000"
          placeholder="这个系统是做什么的"
        />
      </el-form-item>
      <el-form-item label="项目地址（可选）">
        <el-input
          v-model="systemForm.projectUrl"
          maxlength="600"
          clearable
          placeholder="https://github.com/owner/repo 或 https://gitee.com/owner/repo"
        />
        <div class="form-field-hint">
          支持 GitHub、Gitee、GitLab 的公开仓库地址；会自动读取项目最近更新时间、默认分支、语言、Star 数等信息。
          如果获取不到，就只显示你填写的项目地址。
        </div>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="systemDialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="systemSubmitting" @click="submitSystem">
        {{ systemDialogMode === 'create' ? '创建系统' : '保存修改' }}
      </el-button>
    </template>
  </el-dialog>
</template>
