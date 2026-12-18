<script setup lang="ts">
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

defineProps<{ title: string; description: string; emptyMessage: string; action: string }>()
defineEmits<{ open: [] }>()
</script>

<template>
  <section class="workbench-stack admin-compact-stack">
    <WorkbenchHeader compact :title="title" :description="description" />
    <WorkbenchPanel compact title="接入状态">
      <el-empty :description="emptyMessage" :image-size="60"
        ><el-button @click="$emit('open')">{{ action }}</el-button></el-empty
      >
    </WorkbenchPanel>
  </section>
</template>
