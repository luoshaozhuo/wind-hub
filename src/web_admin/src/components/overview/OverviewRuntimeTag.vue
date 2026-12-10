<script setup lang="ts">
import WorkbenchStatus from '../workbench/WorkbenchStatus.vue'
import { runtimeLabel, type Runtime } from '../../domain/overview'

defineProps<{ state: Runtime }>()
</script>

<template>
  <WorkbenchStatus v-if="state === 'running' || state === 'stopped'" :state="state" />
  <el-tag v-else type="info" effect="plain">{{ runtimeLabel[state] }}</el-tag>
</template>
