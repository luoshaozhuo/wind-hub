<script setup lang="ts">
import type { PageId, Workspace } from '../../domain/workspaces'
defineProps<{ workspace: Workspace; active: PageId }>()
defineEmits<{ select: [key: PageId] }>()
</script>

<template>
  <el-menu :default-active="active" class="app-menu" @select="$emit('select', $event)">
    <el-menu-item-group
      v-for="section in workspace.sections"
      :key="section.label"
      :title="section.label"
    >
      <el-menu-item v-for="[key, label] in section.pages" :key="key" :index="key">{{
        label
      }}</el-menu-item>
    </el-menu-item-group>
  </el-menu>
</template>
