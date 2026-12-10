<script setup lang="ts">
import { computed, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { overviewApi } from '../../api/workbench'
import { getHostReachability, LOG_TAIL, OVERVIEW_REFRESH_MS } from '../../domain/overview'

const props = defineProps<{ siteId: string }>()
const hostId = ref('')
const unitId = ref('')
const inventory = useQuery({
  queryKey: ['diagnostics', props.siteId, 'inventory'],
  queryFn: ({ signal }) => overviewApi.snapshot(signal),
})
const units = computed(() =>
  (inventory.data.value?.units ?? []).filter(
    (u) => u.hostId === hostId.value && u.runtime !== 'not-installed',
  ),
)
const reachable = computed(
  () => getHostReachability(inventory.data.value?.hosts ?? [], hostId.value) === 'reachable',
)
const logs = useQuery({
  queryKey: computed(() => ['diagnostics', props.siteId, 'instance-logs', unitId.value] as const),
  queryFn: ({ queryKey, signal }) => overviewApi.logs(queryKey[3], signal),
  enabled: computed(() => Boolean(unitId.value)),
  refetchInterval: computed(() => (reachable.value ? OVERVIEW_REFRESH_MS : false)),
  retry: false,
  gcTime: 0,
})
function changeHost() {
  unitId.value = ''
}
</script>

<template>
  <el-card shadow="never">
    <template #header><h2 class="app-panel-title">模块实例日志</h2></template>
    <el-alert
      v-if="inventory.isError.value"
      type="warning"
      title="无法读取模块实例。"
      :closable="false"
    />
    <el-form label-position="top" class="module-filters">
      <el-form-item label="宿主机">
        <el-select
          v-model="hostId"
          placeholder="选择宿主机"
          class="app-full-width"
          :loading="inventory.isPending.value"
          @change="changeHost"
        >
          <el-option
            v-for="host in inventory.data.value?.hosts"
            :key="host.id"
            :label="host.id + ' · ' + host.address"
            :value="host.id"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="模块实例">
        <el-select
          v-model="unitId"
          :disabled="!hostId"
          placeholder="选择模块实例"
          class="app-full-width"
        >
          <el-option
            v-for="unit in units"
            :key="unit.id"
            :label="unit.title + ' · ' + unit.hostname"
            :value="unit.id"
          />
        </el-select>
      </el-form-item>
    </el-form>
    <el-empty v-if="!unitId" description="请选择宿主机和模块实例" :image-size="60" />
    <template v-else>
      <p class="app-caption">
        最近 {{ LOG_TAIL }} 条 · {{ reachable ? '每秒更新' : '宿主机通信异常，仅显示上次可用日志' }}
      </p>
      <el-alert
        v-if="logs.isError.value"
        type="warning"
        title="日志读取失败。已有记录仍予保留。"
        :closable="false"
      />
      <el-skeleton v-if="logs.isPending.value" :rows="3" animated />
      <el-table
        v-else
        :data="logs.data.value ?? []"
        row-key="id"
        size="small"
        empty-text="暂无可用日志"
      >
        <el-table-column label="时间" min-width="125">
          <template #default="{ row }">{{ new Date(row.time).toLocaleTimeString() }}</template>
        </el-table-column>
        <el-table-column label="级别" prop="level" width="68" />
        <el-table-column label="消息" prop="message" min-width="160" />
      </el-table>
    </template>
  </el-card>
</template>

<style scoped>
.module-filters {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--app-space-3);
}
@media (max-width: 767px) {
  .module-filters {
    grid-template-columns: minmax(0, 1fr);
    gap: 0;
  }
}
</style>
