<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ElMessageBox } from 'element-plus'
import { useQuery } from '@tanstack/vue-query'
import { siteDiagnosticsApi } from '../api/workbench'
import ModuleLogView from '../components/diagnostics/ModuleLogView.vue'
import { modelOf, unitSymbol } from '../domain/devices'
import {
  portGroups,
  type HostObservation,
  type PointObservation,
  type PortGroup,
  type PortObservation,
  type WriteObservation,
} from '../domain/siteDiagnostics'
import { pointsOfTable } from '../domain/points'
import { useConfigStore } from '../stores/config'

const props = defineProps<{ siteId: string }>()
const store = useConfigStore()
const tab = ref<'hosts' | 'ports' | 'protocol' | 'logs'>('hosts')
const netScopes = ref<string[]>([])
const group = ref<PortGroup>('application')
const hostResults = ref<HostObservation[] | null>(null)
const portResults = ref<PortObservation[] | null>(null)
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
const pageSize = 20
let request: AbortController | null = null
let generation = 0

const catalog = useQuery({
  queryKey: ['diagnostics', props.siteId, 'catalog'],
  queryFn: ({ signal }) => siteDiagnosticsApi.catalog(props.siteId, signal),
  retry: false,
})
const devices = computed(() =>
  store.devices.filter((device) => device.enabled && modelOf(store, device)?.point_table),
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
const groupDetail = computed(() => portGroups.find((option) => option.value === group.value)?.ports)
const resultCount = computed(() => {
  if (tab.value === 'hosts') return hostResults.value?.length ?? 0
  if (tab.value === 'ports') return portResults.value?.length ?? 0
  return readings.value?.length ?? 0
})
const start = computed(() => (page.value - 1) * pageSize)
const portState = {
  open: ['开放', 'success'],
  closed: ['关闭', 'info'],
  'not-checked': ['未检测', 'info'],
} as const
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
  hostResults.value = null
  portResults.value = null
  readings.value = null
  command.value = null
  page.value = 1
}
watch([tab, group, netScopes, deviceId, pointId, protocolMode], resetResult, { flush: 'sync' })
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
function runNetwork() {
  if (!netScopes.value.length) return
  const scopes = [...netScopes.value]
  if (tab.value === 'hosts') {
    return run(
      (signal) => siteDiagnosticsApi.hosts(props.siteId, scopes, signal),
      (rows) => {
        hostResults.value = rows
      },
    )
  }
  return run(
    (signal) => siteDiagnosticsApi.ports(props.siteId, scopes, group.value, signal),
    (rows) => {
      portResults.value = rows
    },
  )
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
  const selectedTable = table.value
  const value = writeValue.value
  if (!targetDevice || !selectedPoint || value === undefined || busy.value || confirming.value)
    return
  const token = generation
  confirming.value = true
  try {
    await ElMessageBox.confirm(
      '将向 ' +
        targetDevice.device_id +
        ' / ' +
        selectedPoint.point_id +
        ' 写入 ' +
        value +
        '。仅模拟，不会连接真实设备。',
      '确认模拟单点写入',
      {
        type: 'warning',
        confirmButtonText: '模拟写入',
        confirmButtonType: 'danger',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  } finally {
    confirming.value = false
  }
  if (token !== generation || value !== writeValue.value) return
  await run(
    (signal) =>
      siteDiagnosticsApi.write(
        props.siteId,
        targetDevice.device_id,
        selectedTable,
        selectedPoint.point_id,
        value,
        signal,
      ),
    (result) => {
      command.value = result
    },
  )
}
</script>

<template>
  <section class="site-diagnostics">
    <header class="diagnostic-heading">
      <h1 class="app-section-title">系统诊断</h1>
      <p class="app-body">按当前电场检查网络、设备协议与模块日志。</p>
      <p class="app-caption">Mock 预览：不发起真实网络探测、设备写入或 Docker 操作。</p>
    </header>
    <el-tabs v-model="tab" aria-label="诊断视图">
      <el-tab-pane name="hosts" label="主机探测" />
      <el-tab-pane name="ports" label="端口探测" />
      <el-tab-pane name="protocol" label="协议测试" />
      <el-tab-pane name="logs" label="运行日志" />
    </el-tabs>

    <ModuleLogView v-if="tab === 'logs'" :site-id="siteId" />
    <div v-else class="diagnostic-layout">
      <el-card shadow="never">
        <template #header>
          <h2 class="app-panel-title">{{ tab === 'protocol' ? '设备与点表' : '探测范围' }}</h2>
        </template>
        <el-form
          v-if="tab === 'hosts' || tab === 'ports'"
          label-position="top"
          @submit.prevent="runNetwork"
        >
          <el-form-item label="电场网段">
            <el-select
              v-model="netScopes"
              multiple
              collapse-tags
              collapse-tags-tooltip
              placeholder="选一个或多个网段"
              class="app-full-width"
              :loading="catalog.isPending.value"
              :disabled="busy"
            >
              <el-option
                v-for="scope in catalog.data.value?.networks"
                :key="scope"
                :label="scope"
                :value="scope"
              />
            </el-select>
          </el-form-item>
          <el-form-item v-if="tab === 'ports'" label="端口组">
            <el-select v-model="group" class="app-full-width" :disabled="busy">
              <el-option
                v-for="item in portGroups"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
            <span class="app-caption">TCP {{ groupDetail }}</span>
          </el-form-item>
          <p class="app-caption" v-if="tab === 'hosts'">
            仅列出确认有响应的主机。名称解析失败时仍显示 IP。
          </p>
          <p class="app-caption" v-else>端口开放不代表应用或工业协议可用。</p>
          <div class="diagnostic-actions app-actions">
            <el-button
              type="primary"
              class="app-primary-action"
              native-type="submit"
              :disabled="!netScopes.length || catalog.isError.value"
              :loading="busy"
              >开始探测</el-button
            >
          </div>
        </el-form>
        <el-form v-else label-position="top" @submit.prevent>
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
              title="该设备没有允许模拟写入的测点。"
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
            <span v-if="hostResults || portResults || readings" class="app-caption"
              >{{ resultCount }} 条结果</span
            >
          </div>
        </template>
        <el-alert v-if="error" type="warning" :title="error" :closable="false" />
        <el-skeleton v-else-if="busy" :rows="3" animated />
        <el-table
          v-else-if="tab === 'hosts' && hostResults"
          :data="hostResults.slice(start, start + pageSize)"
          size="small"
          empty-text="所选网段未发现有响应的主机"
        >
          <el-table-column label="IP" prop="ip" min-width="130" />
          <el-table-column label="Hostname" min-width="145">
            <template #default="{ row }">{{ row.hostname || '未解析' }}</template>
          </el-table-column>
        </el-table>
        <el-table
          v-else-if="tab === 'ports' && portResults"
          :data="portResults.slice(start, start + pageSize)"
          size="small"
          empty-text="所选网段未发现探测结果"
        >
          <el-table-column label="IP" prop="ip" min-width="125" />
          <el-table-column label="端口" prop="port" width="75" />
          <el-table-column label="服务" prop="service" min-width="110" />
          <el-table-column label="状态" width="90">
            <template #default="{ row }"
              ><el-tag :type="portState[row.state as PortObservation['state']][1]" size="small">{{
                portState[row.state as PortObservation['state']][0]
              }}</el-tag></template
            >
          </el-table-column>
        </el-table>
        <template v-else-if="tab === 'protocol' && (readings || command)">
          <template v-if="command">
            <el-descriptions :column="1" border size="small">
              <el-descriptions-item label="写入状态"
                ><el-tag :type="writeState[command.outcome][1]" size="small">{{
                  writeState[command.outcome][0]
                }}</el-tag></el-descriptions-item
              >
              <el-descriptions-item label="Mock 写入编码"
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
            <el-table-column label="测点" prop="point" min-width="104" />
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
            <el-table-column label="结果" min-width="110">
              <template #default="{ row }"
                ><span :class="row.error ? 'app-text-fault' : 'app-caption'">{{
                  row.error ?? row.dataType
                }}</span></template
              >
            </el-table-column>
          </el-table>
          <p class="app-caption">字节列是 Mock 标量样本，不是现场网络报文。</p>
        </template>
        <el-empty
          v-else
          :description="tab === 'protocol' ? '选择设备后执行测试' : '选择网段后开始探测'"
          :image-size="60"
        />
        <div v-if="resultCount > pageSize" class="pagination">
          <el-pagination
            v-model:current-page="page"
            :page-size="pageSize"
            :total="resultCount"
            small
            layout="prev, pager, next"
          />
        </div>
      </el-card>
    </div>
  </section>
</template>

<style scoped>
.site-diagnostics {
  min-width: 0;
  --el-color-primary: var(--app-status-info);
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
