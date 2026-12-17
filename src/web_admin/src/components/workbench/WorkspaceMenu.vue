<script setup lang="ts">
import { computed } from 'vue'
import { WORKBENCH_MOCK } from '../../api/workbench'
import { toolCategories } from '../../domain/exploration'
import {
  adminPreviewMenu,
  governancePages,
  previewPageAvailable,
  taskPages,
} from '../../domain/workspaces'
import type { PageId, Workspace } from '../../domain/workspaces'
const props = defineProps<{ workspace: Workspace; active: PageId; farmLocked?: boolean }>()
const isTask = (id: PageId) => taskPages.some(([key]) => key === id)
const activeMenu = computed(() => {
  if (WORKBENCH_MOCK ? governancePages.some(([key]) => key === props.active) : isTask(props.active))
    return 'Pipeline'
  if (toolCategories.some(({ id }) => id === props.active)) return 'AnalysisMethods'
  return props.active
})
const sections = computed(() =>
  props.workspace.id !== 'admin'
    ? props.workspace.sections
    : WORKBENCH_MOCK
      ? adminPreviewMenu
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
    <el-menu-item-group v-for="section in sections" :key="section.label" :title="section.label">
      <el-menu-item
        v-for="[key, label] in section.pages"
        :key="key"
        :index="key"
        :disabled="!previewPageAvailable(workspace.id, key, !farmLocked)"
      >
        {{ label }}
      </el-menu-item>
    </el-menu-item-group>
  </el-menu>
</template>
