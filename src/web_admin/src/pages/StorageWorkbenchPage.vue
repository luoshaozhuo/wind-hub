<script setup lang="ts">
import { useAuditAttempt } from '../composables/useAuditAttempt'
const auditAttempt = useAuditAttempt()
import { useQuery } from '@tanstack/vue-query'
import { WORKBENCH_MOCK, workbenchApi } from '../api/workbench'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchStatus from '../components/workbench/WorkbenchStatus.vue'
import WorkbenchConnection from '../components/workbench/WorkbenchConnection.vue'
const { data, error, isFetching, refetch } = useQuery({
  queryKey: ['workbench', 'storage'],
  queryFn: workbenchApi.storage,
  enabled: WORKBENCH_MOCK,
  retry: false,
})
async function refreshStorage() {
  const record = auditAttempt('刷新落库状态', '数据资产', '访问', '数据治理')
  const result = await refetch()
  record(result.isSuccess ? '成功' : '失败')
}
</script>

<template>
  <div class="workbench-stack">
    <WorkbenchHeader
      title="数据资产"
      description="查看 Kafka 分区进度、缓冲行数与 TDengine 已落库行数。"
    >
      <template v-if="WORKBENCH_MOCK" #actions
        ><el-button :loading="isFetching" @click="refreshStorage">刷新</el-button></template
      >
    </WorkbenchHeader>
    <WorkbenchConnection feature="数据资产" />
    <el-alert v-if="error" :title="error.message" type="error" :closable="false" show-icon />
    <template v-if="data">
      <div class="workbench-grid">
        <el-card shadow="never"
          ><el-statistic title="已落库行数" :value="data.persistedRows"
        /></el-card>
        <el-card shadow="never"
          ><el-statistic title="待写入缓冲行数" :value="data.bufferRows"
        /></el-card>
        <el-card shadow="never"
          ><el-statistic title="结果未知的写入" :value="data.writeUnknown"
        /></el-card>
      </div>
      <WorkbenchPanel title="消费分区">
        <el-table :data="data.partitions">
          <el-table-column prop="topic" label="Kafka Topic" min-width="185" />
          <el-table-column prop="partition" label="分区" width="70" />
          <el-table-column prop="lag" label="积压" width="75" />
          <el-table-column prop="lastConfirmedOffset" label="最后确认 Offset" min-width="135" />
          <el-table-column label="状态" min-width="160"
            ><template #default="{ row }"
              ><WorkbenchStatus :state="row.blockReason ? 'blocked' : 'running'" />
              <span v-if="row.blockReason">{{ row.blockReason }}</span></template
            ></el-table-column
          >
        </el-table>
      </WorkbenchPanel>
    </template>
    <el-skeleton v-else-if="isFetching" animated />
  </div>
</template>
