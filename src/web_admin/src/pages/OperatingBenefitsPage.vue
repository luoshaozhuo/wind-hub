<script setup lang="ts">
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

defineProps<{ title: string; description: string }>()
</script>

<template>
  <div class="workbench-stack admin-compact-stack">
    <WorkbenchHeader compact :title="title" :description="description" />
    <WorkbenchPanel compact title="数据接入">
      <el-empty description="尚未接入运营效益数据" :image-size="60" />
    </WorkbenchPanel>
  </div>
</template>
