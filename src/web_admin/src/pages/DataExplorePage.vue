<script setup lang="ts">
import { useTaskTab } from '../composables/useTaskTab'

import { WORKBENCH_MOCK } from '../api/workbench'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchConnection from '../components/workbench/WorkbenchConnection.vue'
import HistoricalDataQuery from './HistoricalDataQuery.vue'
import RealtimeDataPreview from './RealtimeDataPreview.vue'
defineProps<{ farm: string; seeded: boolean }>()
const tab = useTaskTab('analysis/Explore')
</script>

<template>
  <div class="workbench-stack admin-compact-stack">
    <WorkbenchHeader
      compact
      title="数据工作台"
      description="多通道监看与录波，或查询并下载选定时段的历史数据。"
    />
    <WorkbenchConnection feature="实时数据和历史数据" />
    <el-tabs v-model="tab" aria-label="数据工作台视图">
      <el-tab-pane label="实时数据" name="live" lazy>
        <RealtimeDataPreview
          v-if="WORKBENCH_MOCK && seeded"
          :farm="farm"
          :active="tab === 'live'"
        />
        <el-empty v-else-if="WORKBENCH_MOCK" description="当前风场没有模拟信号。" />
      </el-tab-pane>
      <el-tab-pane label="历史数据" name="history" lazy>
        <HistoricalDataQuery v-if="WORKBENCH_MOCK" :farm="farm" :seeded="seeded" />
      </el-tab-pane>
    </el-tabs>
  </div>
</template>
