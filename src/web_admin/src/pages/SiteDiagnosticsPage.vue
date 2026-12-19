<script setup lang="ts">
import ConfigurationHint from '../components/workbench/ConfigurationHint.vue'
import TablePager from '../components/workbench/TablePager.vue'

import { useTaskTab } from '../composables/useTaskTab'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { confirmAction } from '../composables/useEditGuard'
import { useQuery } from '@tanstack/vue-query'
import { siteDiagnosticsApi } from '../api/workbench'
import ModuleLogView from '../components/diagnostics/ModuleLogView.vue'
import HostProbeView from '../components/diagnostics/HostProbeView.vue'

import { modelOf, unitSymbol } from '../domain/devices'
import type { PointObservation, WriteObservation } from '../domain/siteDiagnostics'
import { pointsOfTable } from '../domain/points'
import { useConfigStore } from '../stores/config'

const props = defineProps<{ siteId: string }>()
const store = useConfigStore()
const tab = useTaskTab('admin/Debug')
const readings = ref<PointObservation[] | null>(null)
const command = ref<WriteObservation | null>(null)
const deviceId = ref('')
const pointId = ref('')
const numeric = ref<number | undefined>()
const boolean = ref<boolean | undefined>()
const protocolMode = ref<'read' | 'write'>('read')
const busy = ref(false)
const confirming = ref(false)
const error = ref('')
const page = ref(1)
const pageSize = ref(20)
let request: AbortController | null = null
let generation = 0

const catalog = useQuery({
  queryKey: ['diagnostics', props.siteId, 'catalog'],
  queryFn: ({ signal }) => siteDiagnosticsApi.catalog(props.siteId, signal),
  enabled: !!props.siteId,
  retry: false,
})
const devices = computed(() =>
  (catalog.data.value?.devices ?? []).filter(
    (device) => device.enabled && modelOf(store, device)?.point_table,
  ),
)
const device = computed(() => devices.value.find((d) => d.device_id === deviceId.value))
const model = computed(() => (device.value ? modelOf(store, device.value) : undefined))
const table = computed(() => model.value?.point_table ?? '')
const allPoints = computed(() => pointsOfTable(store, table.value))
const allowedPoints = computed(() => {
  const ids = catalog.data.value?.writable[deviceId.value] ?? []
  return allPoints.value.filter((p) => ids.includes(p.point_id))
})
const point = computed(() => allowedPoints.value.find((p) => p.point_id === pointId.value))
const writeValue = computed(() =>
  point.value?.data_type === 'bool' ? boolean.value : numeric.value,
)
const resultCount = computed(() => readings.value?.length ?? 0)
const start = computed(() => (page.value - 1) * pageSize.value)
const writeState = {
  confirmed_success: ['写入已确认', 'success'],
  confirmed_failure: ['写入失败', 'danger'],
  unknown: ['结果待确认', 'warning'],
} as const

function resetResult() {
  ++generation
  request?.abort()
  request = null
  busy.value = false
  error.value = ''
  readings.value = null
  command.value = null
  page.value = 1
}
watch([tab, deviceId, pointId, protocolMode], resetResult, { flush: 'sync' })
watch(deviceId, () => {
  pointId.value = ''
})
watch(pointId, () => {
  numeric.value = undefined
  boolean.value = undefined
})
onBeforeUnmount(resetResult)

function formatValue(value: PointObservation['business']) {
  if (value == null) return '—'
  return typeof value === 'number'
    ? new Intl.NumberFormat('en-US', { useGrouping: false, maximumFractionDigits: 8 }).format(value)
    : String(value)
}

async function run<T>(task: (signal: AbortSignal) => Promise<T>, apply: (result: T) => void) {
  if (busy.value) return
  resetResult()
  const own = new AbortController()
  request = own
  const token = generation
  busy.value = true
  try {
    const value = await task(own.signal)
    if (token === generation) apply(value)
  } catch (err) {
    if (token === generation) error.value = err instanceof Error ? err.message : '诊断请求失败。'
  } finally {
    if (token === generation) {
      request = null
      busy.value = false
    }
  }
}
function read() {
  if (!device.value || !table.value || !allPoints.value.length) return
  return run(
    (signal) => siteDiagnosticsApi.read(props.siteId, deviceId.value, table.value, signal),
    (rows) => {
      readings.value = rows
    },
  )
}
async function write() {
  const selectedPoint = point.value
  const targetDevice = device.value
  const info = catalog.data.value
  const operation = info?.operations[deviceId.value]?.[pointId.value]
  if (!info || !operation || !info.config_hash) {
    error.value = '缺少已授权的操作策略。'
    return
  }
  let submit: Awaited<ReturnType<typeof siteDiagnosticsApi.prepareWrite>>
  const value = writeValue.value
  if (!targetDevice || !selectedPoint || value === undefined || busy.value || confirming.value)
    return
  const token = generation
  confirming.value = true
  try {
    submit = await siteDiagnosticsApi.prepareWrite(
      props.siteId,
      targetDevice.device_id,
      operation,
      info.config_hash,
      value,
    )
    if (token !== generation || value !== writeValue.value) return
    await confirmAction(
      '将向 ' +
        targetDevice.device_id +
        ' / ' +
        selectedPoint.point_id +
        ' 写入 ' +
        value +
        '。请确认写入对象、数值与单位。',
      '确认单点写入',
      {
        type: 'warning',
        confirmButtonText: '写入',
        confirmButtonType: 'danger',
        cancelButtonText: '取消',
      },
    )
  } catch (e) {
    if (token === generation && e instanceof Error) error.value = e.message
    return
  } finally {
    confirming.value = false
  }
  if (token !== generation || value !== writeValue.value) return
  await run(submit, (result) => {
    command.value = result
  })
}
</script>

<template>
  <section class="site-diagnostics">
    <header class="diagnostic-heading">
      <h1 class="app-section-title">系统诊断</h1>
      <p class="app-body">按当前电场检查网络、设备协议与模块日志。</p>
      <p class="app-caption">请核对当前风场和目标设备后再执行探测或写入。</p>
      <el-button
        v-if="catalog.isError.value"
        :loading="catalog.isFetching.value"
        @click="catalog.refetch()"
        >重试读取诊断配置</el-button
      >
    </header>
    <el-tabs v-model="tab" aria-label="诊断视图">
      <el-tab-pane name="hosts" label="主机探测" />
      <el-tab-pane name="ports" label="端口探测" />
      <el-tab-pane name="protocol" label="协议测试" />
      <el-tab-pane name="logs" label="运行日志" />
    </el-tabs>

    <ConfigurationHint v-if="!siteId" message="请先选择或新增风场。" to="project" />
    <ConfigurationHint
      v-else-if="tab === 'protocol' && catalog.isSuccess.value && !devices.length"
      message="没有可测试的设备，请检查设备是否启用并关联了点表。"
      to="devices"
    />
    <template v-else-if="tab === 'logs'">
      <ModuleLogView :site-id="siteId" />
    </template>
    <HostProbeView
      v-else-if="tab === 'hosts' || tab === 'ports'"
      :kind="tab"
      :site-id="siteId"
      :instances="catalog.data.value?.instances ?? []"
      :networks="catalog.data.value?.networks ?? []"
      :catalog-pending="!!siteId && catalog.isPending.value"
      :catalog-error="catalog.isError.value"
    />
    <div v-else class="diagnostic-layout">
      <el-card shadow="never">
        <template #header>
          <h2 class="app-panel-title">设备与点表</h2>
        </template>
        <el-form label-position="top" @submit.prevent>
          <el-form-item label="设备">
            <el-select
              v-model="deviceId"
              filterable
              placeholder="选择已配置设备"
              class="app-full-width"
              :disabled="busy || confirming"
            >
              <el-option
                v-for="d in devices"
                :key="d.device_id"
                :label="d.device_id + ' · ' + d.host"
                :value="d.device_id"
              />
            </el-select>
          </el-form-item>
          <el-descriptions v-if="model" :column="1" border size="small">
            <el-descriptions-item label="点表">{{ table }}</el-descriptions-item>
            <el-descriptions-item label="协议">{{
              model.protocol.toUpperCase()
            }}</el-descriptions-item>
            <el-descriptions-item label="测点">{{ allPoints.length }} 个</el-descriptions-item>
          </el-descriptions>
          <el-form-item v-if="device" label="操作" class="app-mt-3">
            <el-radio-group v-model="protocolMode" :disabled="busy || confirming">
              <el-radio-button value="read">读取点表</el-radio-button>
              <el-radio-button value="write">写入单点</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <template v-if="device && protocolMode === 'write'">
            <el-alert
              v-if="!allowedPoints.length"
              title="该设备没有允许写入的测点。"
              type="info"
              :closable="false"
            />
            <el-form-item v-else label="可写测点">
              <el-select
                v-model="pointId"
                filterable
                placeholder="选择测点"
                class="app-full-width"
                :disabled="busy || confirming"
              >
                <el-option
                  v-for="p in allowedPoints"
                  :key="p.point_id"
                  :label="p.point_id + ' · ' + p.data_type"
                  :value="p.point_id"
                />
              </el-select>
            </el-form-item>
            <el-form-item v-if="point" :label="'写入业务值 ' + unitSymbol(store, point.unit)">
              <el-select
                v-if="point.data_type === 'bool'"
                v-model="boolean"
                placeholder="选择布尔值"
                class="app-full-width"
                :disabled="busy || confirming"
              >
                <el-option label="true" :value="true" /><el-option label="false" :value="false" />
              </el-select>
              <el-input-number
                v-else
                v-model="numeric"
                class="app-full-width"
                :disabled="busy || confirming"
              />
            </el-form-item>
          </template>
          <div class="diagnostic-actions app-actions">
            <el-button
              v-if="protocolMode === 'read'"
              type="primary"
              class="app-primary-action"
              :disabled="!device || !allPoints.length"
              :loading="busy"
              @click="read"
              >读取点表</el-button
            >
            <el-button
              v-else
              type="danger"
              plain
              class="app-danger-outline"
              :disabled="!point || writeValue === undefined || confirming"
              :loading="busy"
              @click="write"
              >写入并回读</el-button
            >
          </div>
        </el-form>
        <el-alert
          v-if="catalog.isError.value"
          class="app-mt-3"
          type="warning"
          title="未能读取该电场的诊断配置。"
          :closable="false"
        />
      </el-card>

      <el-card shadow="never">
        <template #header>
          <div class="result-heading">
            <h2 class="app-panel-title">诊断结果</h2>
            <span v-if="readings" class="app-caption">{{ resultCount }} 条结果</span>
          </div>
        </template>
        <el-alert v-if="error" type="warning" :title="error" :closable="false" />
        <el-skeleton v-else-if="busy" :rows="3" animated />
        <template v-else-if="readings || command">
          <template v-if="command">
            <el-descriptions :column="1" border size="small">
              <el-descriptions-item label="写入状态"
                ><el-tag :type="writeState[command.outcome][1]" size="small">{{
                  writeState[command.outcome][0]
                }}</el-tag></el-descriptions-item
              >
              <el-descriptions-item label="写入编码"
                ><code>{{ command.encoded || '—' }}</code></el-descriptions-item
              >
              <el-descriptions-item label="回读">{{
                command.readback ? '已返回' : command.message || '没有回读结果'
              }}</el-descriptions-item>
            </el-descriptions>
            <p v-if="command.readback" class="app-caption">以下为回读数据，不是请求值。</p>
          </template>
          <el-table
            v-if="readings || command?.readback"
            :data="
              command?.readback ? [command.readback] : readings?.slice(start, start + pageSize)
            "
            size="small"
            empty-text="点表没有可读测点"
          >
            <el-table-column label="测点" min-width="125">
              <template #default="{ row }">
                <div>{{ row.point }}</div>
                <div v-if="row.error" class="app-text-fault">{{ row.error }}</div>
              </template>
            </el-table-column>
            <el-table-column label="Raw · Hex" min-width="112">
              <template #default="{ row }"
                ><code>{{ row.raw ?? '—' }}</code></template
              >
            </el-table-column>
            <el-table-column label="协议解码" min-width="100">
              <template #default="{ row }">{{ formatValue(row.decoded) }}</template>
            </el-table-column>
            <el-table-column label="Business" min-width="105">
              <template #default="{ row }"
                >{{ formatValue(row.business) }}
                {{ row.business == null ? '' : row.unit }}</template
              >
            </el-table-column>
            <el-table-column label="协议数据类型" prop="dataType" min-width="118" />
          </el-table>
          <p class="app-caption">字节列仅展示标量编码。</p>
        </template>
        <el-empty v-else description="选择设备后执行测试" :image-size="60" />
        <div v-if="resultCount" class="pagination">
          <TablePager
            v-model:capacity="pageSize"
            v-model:current-page="page"
            :page-size="pageSize"
            :total="resultCount"
          />
        </div>
      </el-card>
    </div>
  </section>
</template>

<style scoped>
.site-diagnostics {
  min-width: 0;
}
.diagnostic-heading {
  display: grid;
  gap: var(--app-space-1);
  margin-bottom: var(--app-space-3);
}
.diagnostic-heading p {
  margin: 0;
}
.diagnostic-layout {
  display: grid;
  grid-template-columns: minmax(var(--app-layout-pane-min-width), 0.7fr) minmax(0, 1.3fr);
  align-items: start;
  gap: var(--app-card-gap);
}
.diagnostic-layout > * {
  min-width: 0;
}
.diagnostic-actions {
  justify-content: flex-end;
  margin-top: var(--app-space-3);
}
.result-heading {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: var(--app-space-2);
  align-items: baseline;
}
@media (max-width: 1199px) {
  .diagnostic-layout {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (max-width: 767px) {
  .diagnostic-actions {
    justify-content: flex-start;
  }
}
</style>
