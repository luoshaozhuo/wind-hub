<script setup lang="ts">
import { useTaskTab } from '../composables/useTaskTab'

import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import HistoricalDataQuery from './HistoricalDataQuery.vue'
import RealtimeDataPreview from './RealtimeDataPreview.vue'
defineProps<{ farm: string }>()
const tab = useTaskTab('analysis/Explore')
</script>

<template>
  <div class="workbench-stack admin-compact-stack">
    <WorkbenchHeader
      compact
      title="数据工作台"
      description="多通道监看与录波，或查询并下载选定时段的历史数据。"
    />

    <el-tabs v-model="tab" aria-label="数据工作台视图">
      <el-tab-pane label="实时数据" name="live" lazy>
        <RealtimeDataPreview v-if="farm" :farm="farm" :active="tab === 'live'" />
        <el-empty v-else description="请先选择风场。" />
      </el-tab-pane>
      <el-tab-pane label="历史数据" name="history" lazy>
        <HistoricalDataQuery :farm="farm" />
      </el-tab-pane>
    </el-tabs>
  </div>
</template>
