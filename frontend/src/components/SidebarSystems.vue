<script setup>
import { Download, MoreFilled, Plus, SwitchButton } from '@element-plus/icons-vue'
import { systemColor } from '../constants'

defineProps({
  systems: { type: Array, default: () => [] },
  currentId: { type: [Number, String], default: null },
})

const emit = defineEmits(['select', 'create', 'edit', 'delete', 'export', 'exit'])

function handleCommand(command, system) {
  emit(command, system)
}
</script>

<template>
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-mark">D</div>
      <div>
        <div class="brand-name">DevBoard</div>
        <div class="brand-sub">个人开发管理台</div>
      </div>
    </div>

    <div class="sidebar-head">
      <span>我的系统</span>
      <el-button text size="small" :icon="Plus" aria-label="新建系统" class="sidebar-add" @click="emit('create')">
        新建
      </el-button>
    </div>

    <div class="system-list">
      <div
        v-for="system in systems"
        :key="system.id"
        class="system-item"
        :class="{ active: system.id === currentId }"
        :title="system.description || system.name"
      >
        <button
          type="button"
          class="system-select"
          :aria-current="system.id === currentId ? 'true' : undefined"
          @click="emit('select', system.id)"
        >
          <span class="system-dot" :style="{ background: systemColor(system.id) }"></span>
          <span class="system-name">{{ system.name }}</span>
          <span v-if="system.open_count > 0" class="system-count" title="未完成需求数">
            {{ system.open_count }}
          </span>
        </button>
        <span class="system-more" @click.stop>
          <el-dropdown trigger="click" @command="(command) => handleCommand(command, system)">
            <el-button text circle size="small" aria-label="系统操作" @click.stop>
              <el-icon><MoreFilled /></el-icon>
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="edit">重命名 / 编辑</el-dropdown-item>
                <el-dropdown-item command="delete" divided>删除系统</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </span>
      </div>
      <div v-if="!systems.length" class="system-empty">
        还没有系统
        <span>点击右上角 + 创建第一个</span>
      </div>
    </div>

    <div class="sidebar-footer">
      <div class="local-note"><span class="local-dot"></span>数据仅保存在本机</div>
      <div class="sidebar-actions">
        <el-button text class="side-action" @click="emit('export')">
          <el-icon><Download /></el-icon>
          导出数据
        </el-button>
        <el-button text class="side-action danger" @click="emit('exit')">
          <el-icon><SwitchButton /></el-icon>
          退出工具
        </el-button>
      </div>
    </div>
  </aside>
</template>
