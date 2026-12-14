<script setup lang="ts">
import { computed } from 'vue'
import { WORKBENCH_MOCK } from '../../api/workbench'
import { toolCategories } from '../../domain/exploration'
import { governancePages, taskPages } from '../../domain/workspaces'
import type { PageId, Workspace } from '../../domain/workspaces'
const props = defineProps<{ workspace: Workspace; active: PageId }>()
const adminPages = [
  {
    label: '运行与运维',
    pages: [
      ['Overview', '系统监控'],
      ['Debug', '系统诊断'],
      ['Config', '系统配置'],
      ['Pipeline', '数据治理'],
      ['Users', '用户管理'],
      ['Audit', '操作审计'],
    ],
  },
] as const
const isTask = (id: PageId) => taskPages.some(([key]) => key === id)
const activeMenu = computed(() => {
  if (
    WORKBENCH_MOCK &&
    (props.active === 'Devices' || props.active === 'Tasks' || props.active === 'Sinks')
  )
    return 'Config'
  if (WORKBENCH_MOCK ? governancePages.some(([key]) => key === props.active) : isTask(props.active))
    return 'Pipeline'
  if (toolCategories.some(({ id }) => id === props.active)) return 'AnalysisMethods'
  return props.active
})
const sections = computed(() =>
  props.workspace.id !== 'admin'
    ? props.workspace.sections
    : WORKBENCH_MOCK
      ? adminPages
      : props.workspace.sections.map((group) => ({
          ...group,
          pages: group.pages.filter(
            ([id]) => id !== 'DataLineage' && (id === 'Pipeline' || !isTask(id)),
          ),
        })),
)
defineEmits<{ select: [key: PageId] }>()
</script>

<template>
  <el-menu :default-active="activeMenu" class="app-menu" @select="$emit('select', $event)">
    <el-menu-item-group v-for="section in sections" :key="section.label">
      <template #title>
        <h2 v-if="workspace.id === 'simulation'" class="workspace-menu-heading">数字风场</h2>
        <template v-else>{{ section.label }}</template>
      </template>
      <el-menu-item v-for="[key, label] in section.pages" :key="key" :index="key">
        {{ label }}
      </el-menu-item>
    </el-menu-item-group>
  </el-menu>
</template>

<style scoped>
.workspace-menu-heading {
  margin: 0;
  color: var(--app-text-primary);
  font-size: var(--app-font-body);
  font-weight: var(--app-font-weight-semibold);
}
</style>
