<script setup lang="ts">
import { nativeFarm } from '../native-config/store'
import { feedback } from '../composables/feedback'
import TablePager from '../components/workbench/TablePager.vue'
import { useAuditAttempt } from '../composables/useAuditAttempt'
const auditAttempt = useAuditAttempt()
import * as echarts from 'echarts'
import { InfoFilled } from '@element-plus/icons-vue'

import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useIntervalFn } from '@vueuse/core'
import { useViewport } from '../composables/useViewport'
import {
  qualityChannelMetricDetail,
  qualityDimensionDetail,
  qualityMetricDetail,
  toApiWindow,
  useQuality,
  type CommunicationEvent,
  type QualityProblem,
  type QualityWindow,
} from '../composables/useQuality'
import { queryClient } from '../api/queryClient'
import { qk } from '../api/queryKeys'
import { runQualityCheck } from '../api/monitoring'
import { baseAxisLabel, baseAxisLine, baseChartOption, baseSplitLine } from '../utils/chartTheme'
import { nowText } from '../utils/format'
import { statusTagType } from '../utils/status'
import DataSourceBadge from '../components/DataSourceBadge.vue'
import { dataSourceState } from '../domain/dataSourceState'

type WindowRange = QualityWindow
type DrawerKind = 'channel-metric' | 'event' | 'data-metric' | 'dimension'
type DrawerTable = 'tasks' | 'devices' | 'errors' | 'problems'

interface QualityDrawer {
  kind: DrawerKind
  title: string
  subtitle: string
  distribution: Array<{ name: string; value: number }>
  tasks: Array<Record<string, string | number>>
  devices: Array<Record<string, string | number>>
  errors: Array<Record<string, string | number>>
  problems: QualityProblem[]
}

const activeTab = ref<'channel' | 'data'>('data')

const dataWindow = ref<WindowRange>('24 h')
const { isMobile, isTablet } = useViewport()

const checking = ref(false)
const autoCheck = ref(false)
const checkInterval = ref(30)
const lastChecked = ref('尚未检查')

const acquisitionPage = ref(1)
const acquisitionPageSize = ref(20)
const eventPage = ref(1)
const eventPageSize = ref(50)

const drawerOpen = ref(false)
const drawer = ref<QualityDrawer | null>(null)
const drawerPages = reactive<Record<DrawerTable, number>>({
  tasks: 1,
  devices: 1,
  errors: 1,
  problems: 1,
})
const drawerPageSizes = reactive<Record<DrawerTable, number>>({
  tasks: 20,
  devices: 20,
  errors: 20,
  problems: 20,
})
const chartEl = ref<HTMLElement | null>(null)
let chart: echarts.ECharts | null = null

// 统一窗口数据源（§11–§15）：切窗口时 summary / events / metrics / dimensions / issues 全部联动。
const dataQuality = useQuality(dataWindow)

const sourceOf = (query: typeof dataQuality.query) =>
  dataSourceState({
    isPending: query.isPending.value,
    isError: query.isError.value,
    hasData: query.data.value != null,
  })

const dataSource = computed(() => sourceOf(dataQuality.query))

// 自动检查：调用后端 /quality/check 立即采样，并按真实时间窗口重算后写回查询缓存。
async function runCheck() {
  if (checking.value) return
  checking.value = true
  const record = auditAttempt('执行数据质量检查', '数据质量', '操作', '数据治理')
  try {
    const selectedWindow = dataWindow.value
    const farm = nativeFarm.value
    const result = await runQualityCheck(toApiWindow(selectedWindow), farm)
    if (nativeFarm.value !== farm) return
    queryClient.setQueryData(qk.quality(selectedWindow, farm), result)
    if (selectedWindow === dataWindow.value) lastChecked.value = nowText()
    record('成功')
  } catch (error) {
    record('失败')
    feedback.error(error instanceof Error ? error.message : '质量检查失败。')
  } finally {
    checking.value = false
  }
}
const autoCheckTimer = useIntervalFn(
  () => void runCheck(),
  computed(() => checkInterval.value * 1000),
  { immediate: false },
)
watch([autoCheck, checkInterval, activeTab], () => {
  if (autoCheck.value && activeTab.value === 'channel') autoCheckTimer.resume()
  else autoCheckTimer.pause()
})

// 通道当前状态由 backend Quality API 从 Runtime device/sink 状态派生。
const acquisitionChannelRows = computed(() => dataQuality.view.value.acquisition)
const acquisitionChannelCount = computed(() => acquisitionChannelRows.value.length)
const pagedAcquisitionChannels = computed(() => {
  const start = (acquisitionPage.value - 1) * acquisitionPageSize.value
  return acquisitionChannelRows.value.slice(start, start + acquisitionPageSize.value)
})
const deliveryChannelRows = computed(() => dataQuality.view.value.delivery)

const channelLabels: Record<string, string> = {
  acquisition_ok: '采集正常',
  acquisition_warning: '采集告警',
  acquisition_failed: '采集失败',
  delivery_failed: '交付失败',
}
const channelSummary = computed(() =>
  dataQuality.view.value.channelSummary.map((m) => ({
    ...m,
    label: channelLabels[m.key] ?? m.label,
  })),
)
const communicationEvents = computed(() => dataQuality.view.value.communicationEvents)
const dataMetrics = computed(() => dataQuality.view.value.dataMetrics)
const dimensionRows = computed(() => dataQuality.view.value.dimensions)
const activeIssues = computed(() => dataQuality.view.value.issues)

const pagedCommunicationEvents = computed(() => {
  const start = (eventPage.value - 1) * eventPageSize.value
  return communicationEvents.value.slice(start, start + eventPageSize.value)
})

watch(dataWindow, () => {
  drawerOpen.value = false
  lastChecked.value = '尚未检查'
  acquisitionPage.value = 1
  eventPage.value = 1
})

function resetDrawerPages() {
  for (const key of Object.keys(drawerPages) as DrawerTable[]) drawerPages[key] = 1
}
function openChannelMetric(metric: (typeof channelSummary.value)[number]) {
  const detail = qualityChannelMetricDetail(metric.key, dataQuality.view.value)
  resetDrawerPages()
  drawer.value = {
    kind: 'channel-metric',
    title: metric.label,
    subtitle: `${dataWindow.value} · ${metric.value}`,
    distribution: detail.distribution,
    tasks: [],
    devices: detail.devices,
    errors: detail.errors,
    problems: [],
  }
  drawerOpen.value = true
  nextTick(renderChart)
}
function openEvent(row: CommunicationEvent) {
  resetDrawerPages()
  drawer.value = {
    kind: 'event',
    title: row.event,
    subtitle: row.object,
    distribution: [],
    tasks: [],
    devices: [{ Object: row.object, State: row.state }],
    errors: [{ Time: row.time, Object: row.object, Error: row.error }],
    problems: [],
  }
  drawerOpen.value = true
}

const dimensionInfo: Record<string, { definition: string; method: string; threshold: string }> = {
  continuity: {
    definition: '判断采集序列是否连续，重点识别中断和连续缺失周期。',
    method: '按 Task 的计划采样周期与实际样本时间序列计算 gap。',
    threshold: 'Normal：无连续缺失；Warning：出现短时 gap；Fault：连续缺失超过 3 个采样周期。',
  },
  timeliness: {
    definition: '判断采集数据是否按 Task 周期及时到达。',
    method: '以数据年龄 / Task 采样周期作为 freshness ratio。',
    threshold: 'Normal ≤ 1.5× period；Warning ≤ 3× period；Fault > 3× period。',
  },
  completeness: {
    definition: '判断计划采样中实际收到的数据是否完整。',
    method: '统计 missing cycles 与 point read failures。',
    threshold: 'Normal ≥ 99.9%；Warning 99%–99.9%；Fault < 99%。',
  },
  validity: {
    definition: '判断接收值是否能够按 Point 定义正确解码和解释。',
    method: '统计 decode、payload、timestamp 与 ordering 异常。',
    threshold: 'Normal：无异常；Warning：少量可恢复异常；Fault：持续无法解码。',
  },
  delivery: {
    definition: '判断采集结果向 Sink 交付时是否丢失或积压。',
    method: '统计 dropped points、queue backlog 与 write failures。',
    threshold: 'Normal：无丢弃且 backlog 正常；Warning：持续积压；Fault：发生丢弃或持续写失败。',
  },
}

const qualityWindows = [
  { label: '1 小时', value: '1 h' },
  { label: '24 小时', value: '24 h' },
  { label: '7 天', value: '7 d' },
]

const metricText: Record<string, { label: string; hint: string }> = {
  expected_points: { label: '应采测点数', hint: '所选时段内运行任务预计采集的测点数' },
  collected_points: { label: '已采测点数', hint: '采集成功的测点数' },
  stale_points: { label: '未及时更新的测点数', hint: '没有新鲜样本的测点数' },
  dropped_points: { label: '丢弃测点数', hint: '交付前被丢弃的测点数' },
}
const dimensionsText: Record<string, string> = {
  continuity: '连续性',
  timeliness: '及时性',
  completeness: '完整性',
  validity: '有效性',
  delivery: '交付完整性',
}
const statusText: Record<string, string> = {
  ok: '正常',
  normal: '正常',
  healthy: '正常',
  warning: '警告',
  critical: '严重',
  fault: '故障',
  failed: '失败',
}
const objectText: Record<string, string> = {
  acquisition: '采集',
  delivery: '交付',
  task: '任务',
  device: '设备',
  point: '测点',
  sink: '分发目标',
}

const localValue = (value: string, labels: Record<string, string>) =>
  labels[value.toLowerCase()] ?? value
const metricCopy = (metric: (typeof dataMetrics.value)[number]) => metricText[metric.key] || metric

function openMetric(metric: (typeof dataMetrics.value)[number]) {
  const detail = qualityMetricDetail(metric.key, dataQuality.view.value)
  resetDrawerPages()
  drawer.value = {
    kind: 'data-metric',
    title: metricCopy(metric).label,
    subtitle: `${metric.value} · ${metricCopy(metric).hint}`,
    distribution: [],
    tasks: detail.tasks,
    devices: detail.devices,
    errors: detail.errors,
    problems: [],
  }
  drawerOpen.value = true
}

function openDimension(row: (typeof dimensionRows.value)[number]) {
  const detail = qualityDimensionDetail(row.key, dataQuality.view.value)
  resetDrawerPages()
  drawer.value = {
    kind: 'dimension',
    title: dimensionsText[row.key] ?? row.dimension,
    subtitle: `${dataWindow.value} · ${row.metric} · ${row.detail}`,
    distribution: detail.distribution,
    tasks: [],
    devices: [],
    errors: detail.problems.map((p) => ({ Object: p.object, Error: p.error })),
    problems: detail.problems,
  }
  drawerOpen.value = true
  nextTick(renderChart)
}

function pageRows<T>(rows: T[], table: DrawerTable) {
  const start = (drawerPages[table] - 1) * drawerPageSizes[table]
  return rows.slice(start, start + drawerPageSizes[table])
}
const pagedDrawerTasks = computed(() => pageRows(drawer.value?.tasks || [], 'tasks'))
const pagedDrawerDevices = computed(() => pageRows(drawer.value?.devices || [], 'devices'))
const pagedDrawerErrors = computed(() => pageRows(drawer.value?.errors || [], 'errors'))
const pagedDrawerProblems = computed(() => pageRows(drawer.value?.problems || [], 'problems'))

function renderChart() {
  chart?.dispose()
  if (!chartEl.value || !drawer.value?.distribution.length) return
  chart = echarts.init(chartEl.value)
  chart.setOption({
    ...baseChartOption(),
    grid: { left: 44, right: 18, top: 20, bottom: 42 },
    xAxis: {
      type: 'category',
      data: drawer.value.distribution.map((x) => x.name),
      axisLine: baseAxisLine(),
      axisLabel: baseAxisLabel(),
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLabel: baseAxisLabel(),
      splitLine: baseSplitLine(),
    },
    series: [{ type: 'bar', barMaxWidth: 54, data: drawer.value.distribution.map((x) => x.value) }],
  })
}
watch(drawerOpen, (open) => {
  if (open && drawer.value?.distribution.length) nextTick(renderChart)
  if (!open) {
    chart?.dispose()
    chart = null
  }
})
function stateType(state: string) {
  return statusTagType(state)
}
onBeforeUnmount(() => {
  chart?.dispose()
})
</script>

<template>
  <div class="quality-page quality-compact">
    <div class="quality-toolbar">
      <el-segmented
        v-model="activeTab"
        aria-label="质量视图"
        :options="[
          { label: '样本质量', value: 'data' },
          { label: '通道质量', value: 'channel' },
        ]"
      />
      <el-segmented v-model="dataWindow" :options="qualityWindows" aria-label="数据质量时间范围" />
    </div>
    <template v-if="activeTab === 'channel'">
      <p v-if="dataSource !== 'valid'" class="source-empty">— · 采集质量数据不可用</p>
      <div v-else class="metric-grid clickable-metrics">
        <el-card
          v-for="metric in channelSummary"
          :key="metric.key"
          shadow="never"
          role="button"
          tabindex="0"
          @keydown.enter.prevent="openChannelMetric(metric)"
          @keydown.space.prevent="openChannelMetric(metric)"
          @click="openChannelMetric(metric)"
        >
          <span>{{ metric.label }}</span
          ><b>{{ metric.value }}</b
          ><small>{{ qualityWindows.find((item) => item.value === dataWindow)?.label }}</small>
        </el-card>
      </div>

      <section class="quality-section">
        <div class="section-head acquisition-head">
          <div>
            <h2>采集通道 <DataSourceBadge :state="dataSource" /></h2>
            <p>可在通信事件中查看设备采集通道的异常详情。</p>
          </div>
          <div class="channel-check-panel">
            <div class="channel-check-actions">
              <div class="auto-check-group">
                <span class="auto-check-label">自动检查</span>
                <el-switch v-model="autoCheck" />
                <el-select v-model="checkInterval" :disabled="!autoCheck" aria-label="自动检查周期">
                  <el-option :value="10" label="10 s" />
                  <el-option :value="30" label="30 s" />
                  <el-option :value="60" label="1 min" />
                </el-select>
              </div>
              <el-button type="primary" :loading="checking" @click="runCheck">立即检查</el-button>
            </div>
            <span class="last-check">上次检查 {{ lastChecked }}</span>
          </div>
        </div>

        <el-card shadow="never">
          <el-table :data="dataSource === 'valid' ? pagedAcquisitionChannels : []">
            <el-table-column prop="object" label="设备" min-width="130" />
            <el-table-column v-if="!isMobile" prop="protocol" label="协议" width="100" />
            <el-table-column label="状态" width="110"
              ><template #default="{ row }"
                ><el-tag :type="stateType(row.state)">{{ row.state }}</el-tag></template
              ></el-table-column
            >
            <el-table-column v-if="!isTablet" prop="target" label="目标" min-width="150" />
            <el-table-column prop="latency" label="延迟" width="90" />
            <el-table-column v-if="!isTablet" prop="timeouts" label="超时次数" width="90" />
            <el-table-column v-if="!isTablet" prop="reconnects" label="重连次数" width="100" />
            <el-table-column prop="issue" label="当前问题" min-width="180" show-overflow-tooltip />
          </el-table>
          <div class="pagination">
            <TablePager
              v-model:capacity="acquisitionPageSize"
              v-model:current-page="acquisitionPage"
              :page-size="acquisitionPageSize"
              :total="acquisitionChannelCount"
            />
          </div>
        </el-card>
      </section>

      <section class="quality-section">
        <div class="section-head">
          <div>
            <h2>交付通道 <DataSourceBadge :state="dataSource" /></h2>
            <p>Sink 交付通道当前状态。</p>
          </div>
        </div>
        <el-card shadow="never">
          <el-table :data="dataSource === 'valid' ? deliveryChannelRows : []">
            <el-table-column prop="object" label="Sink" min-width="130" />
            <el-table-column prop="protocol" label="类型" width="110" />
            <el-table-column label="状态" width="110"
              ><template #default="{ row }"
                ><el-tag :type="stateType(row.state)">{{ row.state }}</el-tag></template
              ></el-table-column
            >
            <el-table-column
              v-if="!isMobile"
              prop="target"
              label="目标"
              min-width="220"
              show-overflow-tooltip
            />
            <el-table-column prop="latency" label="延迟" width="90" />
            <el-table-column prop="issue" label="当前问题" min-width="160" show-overflow-tooltip />
          </el-table>
        </el-card>
      </section>

      <section class="quality-section">
        <div class="section-head">
          <div>
            <h2>通信事件 <DataSourceBadge :state="dataSource" /></h2>
            <p>连接中断、恢复、超时和退化事件。点击事件查看时间与错误信息。</p>
          </div>
        </div>
        <el-card shadow="never">
          <el-table
            :data="dataSource === 'valid' ? pagedCommunicationEvents : []"
            @row-click="openEvent"
            class="clickable-table"
          >
            <el-table-column prop="time" label="时间" min-width="165" />
            <el-table-column prop="object" label="对象" min-width="130" />
            <el-table-column prop="event" label="事件" min-width="150" />
            <el-table-column label="状态" width="105"
              ><template #default="{ row }"
                ><el-tag :type="stateType(row.state)">{{ row.state }}</el-tag></template
              ></el-table-column
            >
            <el-table-column prop="error" label="错误依据" min-width="240" show-overflow-tooltip />
          </el-table>
          <div class="pagination">
            <TablePager
              v-model:capacity="eventPageSize"
              v-model:current-page="eventPage"
              :page-size="eventPageSize"
              :total="communicationEvents.length"
            />
          </div>
        </el-card>
      </section>
    </template>
    <template v-else>
      <div class="quality-toolbar">
        <div>
          <h2 class="app-panel-title">质量指标 <DataSourceBadge :state="dataSource" /></h2>
          <p>点击指标，查看受影响的任务、设备、测点以及错误详情。</p>
        </div>
      </div>
      <p v-if="dataSource !== 'valid'" class="source-empty">— · 数据质量指标不可用</p>
      <div v-else class="metric-grid clickable-metrics">
        <el-card
          v-for="metric in dataMetrics"
          :key="metric.key"
          shadow="never"
          role="button"
          tabindex="0"
          @click="openMetric(metric)"
          @keydown.enter.prevent="openMetric(metric)"
          @keydown.space.prevent="openMetric(metric)"
        >
          <span>{{ metricCopy(metric).label }}</span
          ><b>{{ metric.value }}</b
          ><small>{{ metricCopy(metric).hint }}</small>
        </el-card>
      </div>

      <section class="quality-section">
        <div class="section-head">
          <div>
            <h2 class="app-panel-title">
              质量维度
              <DataSourceBadge :state="dataSource" />
            </h2>
            <p>点击维度查看分布以及质量较差的对象。</p>
          </div>
        </div>
        <div v-if="dataSource !== 'valid'" class="source-empty">— · 质量维度不可用</div>
        <div v-else class="dimension-grid">
          <el-card
            v-for="row in dimensionRows"
            :key="row.key"
            shadow="never"
            class="dimension-card"
            role="button"
            tabindex="0"
            @click="openDimension(row)"
            @keydown.enter.prevent="openDimension(row)"
            @keydown.space.prevent="openDimension(row)"
          >
            <div class="dimension-head">
              <span class="dimension-title">
                <span class="dimension-name app-panel-title">{{
                  dimensionsText[row.key] ?? row.dimension
                }}</span>
                <el-tooltip v-if="dimensionInfo[row.key]" placement="top" :show-after="150">
                  <template #content>
                    <div class="dimension-help">
                      <div><b>定义</b>：{{ dimensionInfo[row.key].definition }}</div>
                      <div><b>计算方法</b>：{{ dimensionInfo[row.key].method }}</div>
                      <div><b>判定阈值</b>：{{ dimensionInfo[row.key].threshold }}</div>
                    </div>
                  </template>
                  <el-icon class="info-icon" @click.stop><InfoFilled /></el-icon>
                </el-tooltip>
              </span>
              <el-tag :type="stateType(row.status)" size="small">{{
                localValue(row.status, statusText)
              }}</el-tag>
            </div>
            <span class="dimension-metric">{{ row.metric }}</span>
            <span class="dimension-detail">{{ row.detail }}</span>
          </el-card>
        </div>
      </section>

      <section class="quality-section">
        <div class="section-head">
          <div>
            <h2 class="app-panel-title">
              当前数据问题
              <DataSourceBadge :state="dataSource" />
            </h2>
            <p>当前未恢复的问题直接展示。</p>
          </div>
        </div>
        <el-card shadow="never">
          <el-table :data="dataSource === 'valid' ? activeIssues : []">
            <el-table-column label="级别" width="90"
              ><template #default="{ row }"
                ><el-tag :type="stateType(row.level)">{{
                  localValue(row.level, statusText)
                }}</el-tag></template
              ></el-table-column
            >
            <el-table-column prop="object" label="对象" min-width="140" />
            <el-table-column v-if="!isMobile" prop="kind" label="类型" width="90">
              <template #default="{ row }">{{ localValue(row.kind, objectText) }}</template>
            </el-table-column>
            <el-table-column prop="dimension" label="质量维度" min-width="120">
              <template #default="{ row }">{{
                localValue(row.dimension, dimensionsText)
              }}</template>
            </el-table-column>
            <el-table-column prop="issue" label="问题" min-width="180" />
            <el-table-column v-if="!isTablet" prop="duration" label="持续时间" width="100" />
            <el-table-column prop="error" label="最近错误" min-width="220" show-overflow-tooltip />
          </el-table>
        </el-card>
      </section>
    </template>

    <el-drawer
      v-model="drawerOpen"
      :title="drawer?.title || '数据质量详情'"
      :size="isMobile ? '100%' : 'min(var(--app-drawer-width-md), 86vw)'"
      append-to-body
    >
      <template v-if="drawer">
        <p class="drawer-subtitle">{{ drawer.subtitle }}</p>

        <section v-if="drawer.distribution.length" class="drawer-section">
          <h3>分布</h3>
          <div ref="chartEl" class="distribution-chart"></div>
        </section>

        <section v-if="drawer.kind === 'dimension'" class="drawer-section">
          <h3>问题对象</h3>
          <el-table :data="pagedDrawerProblems" empty-text="暂无问题对象">
            <el-table-column prop="object" label="对象" min-width="160" />
            <el-table-column prop="kind" label="类型" width="90" />
            <el-table-column prop="metric" label="指标" min-width="130" />
            <el-table-column v-if="!isMobile" prop="expected" label="预期" min-width="130" />
            <el-table-column label="状态" width="100"
              ><template #default="{ row }"
                ><el-tag :type="stateType(row.state)">{{
                  localValue(row.state, statusText)
                }}</el-tag></template
              ></el-table-column
            >
            <el-table-column prop="error" label="错误" min-width="180" show-overflow-tooltip />
          </el-table>
          <div class="pagination">
            <TablePager
              v-model:capacity="drawerPageSizes.problems"
              v-model:current-page="drawerPages.problems"
              :page-size="drawerPageSizes.problems"
              :total="drawer.problems.length"
            />
          </div>
        </section>

        <section v-if="drawer.tasks.length" class="drawer-section">
          <h3>受影响任务</h3>
          <el-table :data="pagedDrawerTasks"
            ><el-table-column
              v-for="key in Object.keys(drawer.tasks[0] || {})"
              :key="key"
              :prop="key"
              :label="key"
              min-width="130"
          /></el-table>
          <div class="pagination">
            <TablePager
              v-model:capacity="drawerPageSizes.tasks"
              v-model:current-page="drawerPages.tasks"
              :page-size="drawerPageSizes.tasks"
              :total="drawer.tasks.length"
            />
          </div>
        </section>

        <section v-if="drawer.devices.length" class="drawer-section">
          <h3>受影响设备或对象</h3>
          <el-table :data="pagedDrawerDevices"
            ><el-table-column
              v-for="key in Object.keys(drawer.devices[0] || {})"
              :key="key"
              :prop="key"
              :label="key"
              min-width="130"
          /></el-table>
          <div class="pagination">
            <TablePager
              v-model:capacity="drawerPageSizes.devices"
              v-model:current-page="drawerPages.devices"
              :page-size="drawerPageSizes.devices"
              :total="drawer.devices.length"
            />
          </div>
        </section>

        <section v-if="drawer.errors.length" class="drawer-section">
          <h3>错误与依据</h3>
          <el-table :data="pagedDrawerErrors"
            ><el-table-column
              v-for="key in Object.keys(drawer.errors[0] || {})"
              :key="key"
              :prop="key"
              :label="key"
              min-width="150"
          /></el-table>
          <div class="pagination">
            <TablePager
              v-model:capacity="drawerPageSizes.errors"
              v-model:current-page="drawerPages.errors"
              :page-size="drawerPageSizes.errors"
              :total="drawer.errors.length"
            />
          </div>
        </section>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.quality-compact {
  container-type: inline-size;
}
.quality-compact .quality-toolbar,
.quality-compact .section-head {
  gap: var(--app-space-2);
  margin-block-end: var(--app-space-2);
}
.quality-compact .quality-toolbar .app-panel-title,
.quality-compact .section-head .app-panel-title {
  font-size: var(--app-font-panel-title);
}
.quality-compact .quality-toolbar p,
.quality-compact .section-head p,
.quality-compact .dimension-detail,
.quality-compact .metric-grid small {
  font-size: var(--app-font-label);
  line-height: var(--app-line-height-compact);
}
.quality-compact .quality-section {
  margin-block-start: var(--app-space-3);
}
.quality-compact .metric-grid,
.quality-compact .dimension-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--app-space-2);
  margin-block-end: 0;
}
.quality-compact .metric-grid :deep(.el-card__body),
.quality-compact .dimension-card :deep(.el-card__body) {
  gap: var(--app-space-1);
  padding: var(--app-space-2) var(--app-space-3);
}
.quality-compact .dimension-head {
  flex-wrap: wrap;
}
.quality-compact .metric-grid b {
  line-height: var(--app-line-height-compact);
}
.quality-compact .quality-section :deep(.el-table) {
  --el-table-row-hover-bg-color: var(--app-bg-subtle);
}
@container (min-width: 54rem) {
  .quality-compact .metric-grid,
  .quality-compact .dimension-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
@container (max-width: 28rem) {
  .quality-compact .metric-grid,
  .quality-compact .dimension-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.source-empty {
  padding: var(--app-space-3);
  color: var(--app-text-muted);
}
.quality-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--app-space-4);
  margin-bottom: var(--app-space-4);
}
.quality-toolbar h2 {
  margin: 0;
  font-size: var(--app-font-section-title);
}
.quality-toolbar p {
  margin: var(--app-space-1) 0 0;
  color: var(--app-text-muted);
  font-size: var(--app-font-body);
}
.channel-check-panel {
  display: grid;
  justify-items: end;
  gap: var(--app-space-1);
  flex-shrink: 0;
}
.channel-check-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--app-space-3);
  white-space: nowrap;
}
.auto-check-group {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
  white-space: nowrap;
  flex-shrink: 0;
}
.auto-check-group .el-select {
  width: 6rem;
}
.auto-check-label {
  font-size: var(--app-font-body);
  line-height: var(--app-line-height-body);
  font-weight: var(--app-font-weight-regular);
  color: var(--app-text-primary);
  white-space: nowrap;
}
.last-check {
  color: var(--app-text-muted);
  font-size: var(--app-font-label);
  line-height: var(--app-line-height-body);
  white-space: nowrap;
}
.metric-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--app-space-3);
  margin-bottom: var(--app-space-6);
}
.metric-grid :deep(.el-card__body) {
  display: grid;
  gap: var(--app-space-1);
}
.metric-grid span {
  color: var(--app-text-secondary);
  font-size: var(--app-font-label);
}
.metric-grid b {
  font-size: var(--app-font-metric);
  font-weight: var(--app-font-weight-semibold);
}
.metric-grid small {
  color: var(--app-text-muted);
}
.clickable-metrics :deep(.el-card),
.dimension-card,
.clickable-table :deep(.el-table__row) {
  cursor: pointer;
}
.quality-section {
  margin-top: var(--app-space-6);
}
.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--app-space-4);
  margin-bottom: var(--app-space-3);
}
.section-head h2,
.drawer-section h3 {
  margin: 0;
  font-size: var(--app-font-section-title);
}
.section-head p,
.drawer-subtitle {
  margin: var(--app-space-1) 0 0;
  color: var(--app-text-muted);
  font-size: var(--app-font-body);
}
.dimension-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--app-space-3);
}
.dimension-card :deep(.el-card__body) {
  display: grid;
  gap: var(--app-space-2);
}
.dimension-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--app-space-2);
}
.dimension-title {
  display: flex;
  align-items: center;
  gap: var(--app-space-1);
}
.info-icon {
  color: var(--app-text-muted);
  cursor: help;
}
.dimension-name {
  display: inline-flex;
  align-items: center;
}
.dimension-metric {
  color: var(--app-text-primary);
  font-size: var(--app-font-body);
  line-height: var(--app-line-height-compact);
  font-weight: var(--app-font-weight-semibold);
}
.dimension-detail {
  color: var(--app-text-secondary);
  font-size: var(--app-font-body);
  line-height: var(--app-line-height-body);
  font-weight: var(--app-font-weight-regular);
}
.dimension-help {
  max-width: var(--app-tooltip-max-width);
  display: grid;
  gap: var(--app-space-2);
  line-height: var(--app-line-height-body);
}
.drawer-section {
  margin-top: var(--app-space-6);
}
.distribution-chart {
  height: var(--app-chart-height-md);
}
@media (max-width: 1199px) {
  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .dimension-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .acquisition-head {
    align-items: stretch;
    flex-direction: column;
  }
  .channel-check-panel {
    justify-items: start;
  }
  .channel-check-actions {
    justify-content: flex-start;
  }
}
@media (max-width: 767px) {
  .quality-toolbar {
    align-items: flex-start;
    flex-direction: column;
  }
  .channel-check-panel {
    width: 100%;
  }
  .channel-check-actions {
    width: 100%;
    align-items: flex-start;
    flex-wrap: wrap;
  }
  .auto-check-group {
    flex-wrap: nowrap;
  }
  .metric-grid,
  .dimension-grid {
    grid-template-columns: 1fr;
  }
  .distribution-chart {
    height: var(--app-chart-height-sm);
  }
}
</style>
