<script setup lang="ts">
import OverviewCommunicationTag from './OverviewCommunicationTag.vue'
import WorkbenchStatus from '../workbench/WorkbenchStatus.vue'
import { runtimeLabel, type DisplayRuntime } from '../../domain/overview'

defineProps<{ state: DisplayRuntime }>()
</script>

<template>
  <WorkbenchStatus v-if="state === 'running' || state === 'stopped'" :state="state" />
  <OverviewCommunicationTag v-else-if="state === 'unreachable'" state="unreachable" qualified />
  <el-tag v-else class="app-status-tag app-state-info" type="info" effect="plain">{{
    runtimeLabel[state]
  }}</el-tag>
</template>
