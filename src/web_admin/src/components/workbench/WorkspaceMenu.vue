<script setup lang="ts">
import { computed } from 'vue'
import { WORKBENCH_MOCK } from '../../api/workbench'
import { toolCategories } from '../../domain/exploration'
import { taskPages } from '../../domain/workspaces'
import type { PageId, Workspace } from '../../domain/workspaces'
const props = defineProps<{ workspace: Workspace; active: PageId }>()
const adminPages = [
  {
    label: '运行与运维',
    pages: [
      ['Overview', '系统信息'],
      ['Debug', '系统诊断'],
      ['Config', '系统配置'],
      ['Pipeline', '任务管理'],
      ['Users', '用户管理'],
      ['Audit', '审计数据'],
    ],
  },
] as const
const isTask = (id: PageId) => taskPages.some(([key]) => key === id)
const activeMenu = computed(() => (isTask(props.active) ? 'Pipeline' : props.active))
const sections = computed(() =>
  props.workspace.id !== 'admin'
    ? props.workspace.sections
    : WORKBENCH_MOCK
      ? adminPages
      : props.workspace.sections.map((group) => ({
          ...group,
          pages: group.pages.filter(([id]) => id === 'Pipeline' || !isTask(id)),
        })),
)
defineEmits<{ select: [key: PageId] }>()
</script>

<template>
  <el-menu
    :default-active="activeMenu"
    :default-openeds="workspace.id === 'analysis' ? ['AnalysisMethods'] : []"
    class="app-menu"
    @select="$emit('select', $event)"
  >
    <el-menu-item-group v-for="section in sections" :key="section.label" :title="section.label">
      <template v-for="[key, label] in section.pages" :key="key">
        <el-sub-menu v-if="key === 'AnalysisMethods'" :index="key">
          <template #title>{{ label }}</template>
          <el-menu-item v-for="category in toolCategories" :key="category.id" :index="category.id">
            {{ category.label }}
          </el-menu-item>
        </el-sub-menu>
        <el-menu-item v-else :index="key">{{ label }}</el-menu-item>
      </template>
    </el-menu-item-group>
  </el-menu>
</template>
