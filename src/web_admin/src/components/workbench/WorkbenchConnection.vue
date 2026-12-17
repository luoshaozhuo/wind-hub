<script setup lang="ts">
import { WORKBENCH_MOCK } from '../../api/workbench'
defineProps<{ feature: string }>()
</script>

<template>
  <el-alert
    v-if="!WORKBENCH_MOCK"
    :title="`${feature}尚未接入本版本的 Web API。`"
    type="warning"
    :closable="false"
    show-icon
  />
</template>
