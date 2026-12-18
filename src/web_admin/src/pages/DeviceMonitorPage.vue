<script setup lang="ts">
import TablePager from '../components/workbench/TablePager.vue'
import { useTableViewport } from '../composables/useTableViewport'

import { computed, ref, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { previewDevices } from '../mocks/farmCatalog'
import { WORKBENCH_MOCK } from '../api/workbench'
import { fetchDeviceDataPage, fetchPreviewFarmDeviceData } from '../api/devices'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { useConfigStore } from '../stores/config'
import { formatTimestamp } from '../utils/format'

const props = defineProps<{ siteId: string }>()
const store = useConfigStore()
const deviceId = ref('')
const page = ref(1)
const { tableViewport, tableHeight, pageSize, capacity } = useTableViewport(page, 20)
const devices = computed(() =>
  WORKBENCH_MOCK
    ? previewDevices(props.siteId, store.systemInfo.siteId.trim(), store.devices)
    : props.siteId && props.siteId === store.systemInfo.siteId.trim()
      ? store.devices
      : [],
)
const selected = computed(() => devices.value.find((device) => device.device_id === deviceId.value))
watch(
  deviceId,
  () => {
    page.value = 1
  },
  { flush: 'sync' },
)
const data = useQuery({
  queryKey: computed(
    () => ['device-monitor', props.siteId, deviceId.value, page.value, pageSize.value] as const,
  ),
  queryFn: ({ queryKey, signal }) =>
    WORKBENCH_MOCK
      ? fetchPreviewFarmDeviceData(queryKey[1], queryKey[2], queryKey[3], queryKey[4], signal)
      : fetchDeviceDataPage(queryKey[2], queryKey[3], queryKey[4], signal),
  enabled: computed(() => Boolean(selected.value)),
  refetchInterval: 1000,
  retry: false,
})
const rows = computed(() => data.data.value?.items ?? [])
const total = computed(() => data.data.value?.page.total ?? 0)
function observedAt(value?: string | null) {
  if (!value) return '—'
  const time = new Date(value)
  return Number.isFinite(time.getTime()) ? formatTimestamp(time) : '—'
}
function shownValue(value: unknown) {
  return typeof value === 'number' || typeof value === 'boolean' || typeof value === 'string'
    ? String(value)
    : '—'
}
</script>

<template>
  <section class="workbench-stack admin-compact-stack">
    <WorkbenchHeader
      compact
      title="设备总览"
      description="查看当前风场设备的最新测点、质量和源时间。此页只读。"
    />
    <WorkbenchPanel compact title="设备测点">
      <el-form class="monitor-select" label-position="top" @submit.prevent>
        <el-form-item label="设备实例">
          <el-select
            v-model="deviceId"
            filterable
            placeholder="选择当前风场的一台设备"
            :disabled="!devices.length"
          >
            <el-option
              v-for="d in devices"
              :key="d.device_id"
              :label="d.device_id + ' · ' + d.host"
              :value="d.device_id"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <el-empty
        v-if="!selected"
        :description="
          !siteId
            ? '请先在系统配置选择风场'
            : devices.length
              ? '请选择设备实例'
              : '当前风场尚未添加设备'
        "
        :image-size="60"
      />
      <template v-else>
        <el-alert
          v-if="data.isError.value"
          :closable="false"
          type="warning"
          :title="data.data.value ? '读取失败，已有结果仅供参考。' : '读取失败，请重试。'"
        />
        <el-skeleton v-if="data.isPending.value" :rows="4" animated />
        <div v-else-if="data.data.value" ref="tableViewport" class="app-fit-table">
          <el-table
            :height="tableHeight"
            :data="rows"
            row-key="point_id"
            size="small"
            empty-text="暂无测点数据"
            aria-label="设备测点"
          >
            <el-table-column label="Point ID" prop="point_id" min-width="120" />
            <el-table-column label="业务点" prop="variable_name" min-width="130" />
            <el-table-column label="最新值" min-width="90">
              <template #default="{ row }">{{ shownValue(row.value) }}</template>
            </el-table-column>
            <el-table-column label="单位" min-width="78">
              <template #default="{ row }">{{ row.unit_symbol || '—' }}</template>
            </el-table-column>
            <el-table-column label="质量" min-width="95">
              <template #default="{ row }">
                <el-tag
                  :type="
                    row.quality?.toLowerCase() === 'good'
                      ? 'success'
                      : row.quality?.toLowerCase() === 'bad'
                        ? 'danger'
                        : 'info'
                  "
                  effect="plain"
                  size="small"
                  >{{ row.quality || '未确认' }}</el-tag
                >
              </template>
            </el-table-column>
            <el-table-column label="源时间" min-width="168">
              <template #default="{ row }">{{ observedAt(row.timestamp) }}</template>
            </el-table-column>
          </el-table>
          <TablePager
            automatic
            v-model:capacity="capacity"
            v-model:current-page="page"
            :page-size="pageSize"
            :total="total"
          />
        </div>
      </template>
    </WorkbenchPanel>
  </section>
</template>
<style scoped>
.monitor-select {
  width: min(100%, var(--app-field-width-lg));
}
</style>
