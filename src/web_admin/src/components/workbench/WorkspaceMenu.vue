<script setup lang="ts">
import { computed } from 'vue'
import { WORKBENCH_MOCK } from '../../api/workbench'
import type { PageId, Workspace } from '../../domain/workspaces'
const props = defineProps<{ workspace: Workspace; active: PageId }>()
const adminPages = [
  {
    label: '运行与运维',
    pages: [
      ['Overview', '系统信息'],
      ['Debug', '系统诊断'],
      ['Config', '系统配置'],
    ],
  },
] as const
const sections = computed(() =>
  WORKBENCH_MOCK && props.workspace.id === 'admin' ? adminPages : props.workspace.sections,
)
defineEmits<{ select: [key: PageId] }>()
</script>

<template>
  <el-menu :default-active="active" class="app-menu" @select="$emit('select', $event)">
    <el-menu-item-group v-for="section in sections" :key="section.label" :title="section.label">
      <el-menu-item v-for="[key, label] in section.pages" :key="key" :index="key">{{
        label
      }}</el-menu-item>
    </el-menu-item-group>
  </el-menu>
</template>
