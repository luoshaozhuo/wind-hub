<script setup lang="ts">
import WorkbenchStatus from '../workbench/WorkbenchStatus.vue'
import { runtimeLabel, type DisplayRuntime } from '../../domain/overview'

defineProps<{ state: DisplayRuntime }>()
</script>

<template>
  <WorkbenchStatus v-if="state === 'running' || state === 'stopped'" :state="state" />
  <el-tag
    v-else-if="state === 'unreachable'"
    class="app-status-tag app-state-danger"
    type="danger"
    effect="light"
    >不可达</el-tag
  >
  <el-tag v-else class="app-status-tag app-state-info" type="info" effect="plain">{{
    runtimeLabel[state]
  }}</el-tag>
</template>
