<script setup lang="ts">
type State = 'running' | 'stopped' | 'degraded' | 'pending' | 'ready' | 'blocked'
defineProps<{ state: State }>()
const states = {
  running: { type: 'success', label: '运行中' },
  stopped: { type: 'info', label: '已停止' },
  degraded: { type: 'warning', label: '有告警' },
  pending: { type: 'warning', label: '待处理' },
  ready: { type: 'success', label: '就绪' },
  blocked: { type: 'danger', label: '阻塞' },
} as const
</script>

<template>
  <el-tag :type="states[state].type" effect="light">{{ states[state].label }}</el-tag>
</template>
