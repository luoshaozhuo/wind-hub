<script setup lang="ts">
import { WORKBENCH_MOCK } from '../../api/workbench'
defineProps<{ feature: string }>()
</script>

<template>
  <el-alert
    :title="
      WORKBENCH_MOCK
        ? 'Mock 环境：操作仅影响当前演示，不连接真实系统。'
        : `${feature}尚未接入本版本的 Web API。`
    "
    :type="WORKBENCH_MOCK ? 'info' : 'warning'"
    :closable="false"
    show-icon
  />
</template>
