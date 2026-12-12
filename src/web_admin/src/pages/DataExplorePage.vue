<script setup lang="ts">
import { ref } from 'vue'
import { WORKBENCH_MOCK } from '../api/workbench'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchConnection from '../components/workbench/WorkbenchConnection.vue'
import HistoricalDataQuery from './HistoricalDataQuery.vue'
import RealtimeDataPreview from './RealtimeDataPreview.vue'
const tab = ref('live')
</script>

<template>
  <div class="workbench-stack admin-compact-stack">
    <WorkbenchHeader
      compact
      title="数据工作台"
      description="查看实时波形，或查询并导出选定时段的历史数据。"
    />
    <WorkbenchConnection feature="实时数据和历史数据" />
    <el-tabs v-if="WORKBENCH_MOCK" v-model="tab" aria-label="数据工作台视图">
      <el-tab-pane label="实时数据" name="live" lazy>
        <RealtimeDataPreview :active="tab === 'live'" />
      </el-tab-pane>
      <el-tab-pane label="历史数据" name="history" lazy>
        <HistoricalDataQuery />
      </el-tab-pane>
    </el-tabs>
  </div>
</template>
