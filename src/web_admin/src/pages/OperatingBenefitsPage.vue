<script setup lang="ts">
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

defineProps<{ title: string; description: string }>()
</script>

<template>
  <div class="workbench-stack">
    <WorkbenchHeader :title="title" :description="description" />
    <WorkbenchPanel compact title="数据接入">
      <el-empty description="尚未接入运营效益数据" :image-size="80" />
    </WorkbenchPanel>
  </div>
</template>
