<script setup lang="ts">
import { computed } from 'vue'

import { toolCategories } from '../../domain/exploration'
import { adminPreviewMenu, governancePages, previewPageAvailable } from '../../domain/workspaces'
import type { PageId, Workspace } from '../../domain/workspaces'
const props = defineProps<{
  workspace: Workspace
  active: PageId
  farmLocked?: boolean
  horizontal?: boolean
}>()
const activeMenu = computed(() => {
  if (governancePages.some(([key]) => key === props.active)) return 'Pipeline'
  if (toolCategories.some(({ id }) => id === props.active)) return 'AnalysisMethods'
  return props.active
})
const sections = computed(() =>
  props.workspace.id === 'admin' ? adminPreviewMenu : props.workspace.sections,
)
defineEmits<{ select: [key: PageId] }>()
</script>

<template>
  <el-menu
    :mode="horizontal ? 'horizontal' : 'vertical'"
    :default-active="activeMenu"
    class="app-menu"
    @select="$emit('select', $event)"
  >
    <template v-for="section in sections" :key="section.label">
      <li v-if="!horizontal" class="el-menu-item-group__title" role="presentation">
        {{ section.label }}
      </li>
      <el-menu-item
        v-for="[key, label] in section.pages"
        :key="key"
        :index="key"
        :disabled="!previewPageAvailable(workspace.id, key, !farmLocked)"
      >
        {{ label }}
      </el-menu-item>
    </template>
  </el-menu>
</template>
