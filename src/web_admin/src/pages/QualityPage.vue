<script setup lang="ts">
import { useAuditAttempt } from '../composables/useAuditAttempt'
const auditAttempt = useAuditAttempt()
import * as echarts from 'echarts'
import { InfoFilled } from '@element-plus/icons-vue'
import { ElTabPane, ElTabs } from 'element-plus'
import { WORKBENCH_MOCK } from '../api/workbench'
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

const activeTab = ref<'channel' | 'data'>(WORKBENCH_MOCK ? 'data' : 'channel')
const channelWindow = ref<WindowRange>('24 h')
const dataWindow = ref<WindowRange>('24 h')
const { isMobile, isTablet } = useViewport()

const checking = ref(false)
const autoCheck = ref(false)
const checkInterval = ref(30)
const lastChecked = ref('Never')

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
  tasks: 10,
  devices: 10,
  errors: 10,
  problems: 10,
})
const chartEl = ref<HTMLElement | null>(null)
let chart: echarts.ECharts | null = null

// 统一窗口数据源（§11–§15）：切窗口时 summary / events / metrics / dimensions / issues 全部联动。
const dataQuality = useQuality(dataWindow)
const channelQuality = WORKBENCH_MOCK ? dataQuality : useQuality(channelWindow)
const sourceOf = (query: typeof channelQuality.query) =>
  dataSourceState({
    isPending: query.isPending.value,
    isError: query.isError.value,
    hasData: query.data.value != null,
  })
const channelSource = computed(() => sourceOf(channelQuality.query))
const dataSource = computed(() => sourceOf(dataQuality.query))

// Auto Check：调用后端 /quality/check 立即采样，并按真实时间窗口重算后写回查询缓存。
async function runCheck() {
  if (checking.value) return
  checking.value = true
  const record = auditAttempt('执行数据质量检查', '数据质量', '操作', '数据治理')
  try {
    const channelResult = await runQualityCheck(toApiWindow(channelWindow.value))
    queryClient.setQueryData(qk.quality(channelWindow.value), channelResult)
    if (dataWindow.value !== channelWindow.value) {
      const dataResult = await runQualityCheck(toApiWindow(dataWindow.value))
      queryClient.setQueryData(qk.quality(dataWindow.value), dataResult)
    }
    lastChecked.value = nowText()
    record('成功')
  } catch (error) {
    record('失败')
    throw error
  } finally {
    checking.value = false
  }
}
const autoCheckTimer = useIntervalFn(
  () => void runCheck(),
  computed(() => checkInterval.value * 1000),
  { immediate: false },
)
watch([autoCheck, checkInterval], () => {
  if (autoCheck.value) autoCheckTimer.resume()
  else autoCheckTimer.pause()
})

// 通道当前状态由 backend Quality API 从 Runtime device/sink 状态派生。
const acquisitionChannelRows = computed(() => channelQuality.view.value.acquisition)
const acquisitionChannelCount = computed(() => acquisitionChannelRows.value.length)
const pagedAcquisitionChannels = computed(() => {
  const start = (acquisitionPage.value - 1) * acquisitionPageSize.value
  return acquisitionChannelRows.value.slice(start, start + acquisitionPageSize.value)
})
const deliveryChannelRows = computed(() => channelQuality.view.value.delivery)

const channelSummary = computed(() => channelQuality.view.value.channelSummary)
const communicationEvents = computed(() => channelQuality.view.value.communicationEvents)
const dataMetrics = computed(() => dataQuality.view.value.dataMetrics)
const dimensionRows = computed(() => dataQuality.view.value.dimensions)
const activeIssues = computed(() => dataQuality.view.value.issues)

const pagedCommunicationEvents = computed(() => {
  const start = (eventPage.value - 1) * eventPageSize.value
  return communicationEvents.value.slice(start, start + eventPageSize.value)
})

watch(channelWindow, () => {
  acquisitionPage.value = 1
  eventPage.value = 1
})
watch(acquisitionPageSize, () => {
  acquisitionPage.value = 1
})
watch(eventPageSize, () => {
  eventPage.value = 1
})

function resetDrawerPages() {
  for (const key of Object.keys(drawerPages) as DrawerTable[]) drawerPages[key] = 1
}
function openChannelMetric(metric: (typeof channelSummary.value)[number]) {
  const detail = qualityChannelMetricDetail(metric.key, channelQuality.view.value)
  resetDrawerPages()
  drawer.value = {
    kind: 'channel-metric',
    title: metric.label,
    subtitle: `${channelWindow.value} · ${metric.value}`,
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

const qualityWindows = WORKBENCH_MOCK
  ? [
      { label: '1 小时', value: '1 h' },
      { label: '24 小时', value: '24 h' },
      { label: '7 天', value: '7 d' },
    ]
  : ['1 h', '24 h', '7 d']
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
const localized = (english: string, chinese: string) => (WORKBENCH_MOCK ? chinese : english)
const localValue = (value: string, labels: Record<string, string>) =>
  WORKBENCH_MOCK ? (labels[value.toLowerCase()] ?? value) : value
const metricCopy = (metric: (typeof dataMetrics.value)[number]) =>
  (WORKBENCH_MOCK && metricText[metric.key]) || metric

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
    title: WORKBENCH_MOCK ? (dimensionsText[row.key] ?? row.dimension) : row.dimension,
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
  <div class="quality-page" :class="{ 'quality-mock': WORKBENCH_MOCK }">
    <div v-if="!WORKBENCH_MOCK" class="head">
      <div>
        <h1>Quality</h1>
        <p>采集链路质量、数据质量与异常定位</p>
      </div>
    </div>

    <component
      :is="WORKBENCH_MOCK ? 'div' : ElTabs"
      v-bind="WORKBENCH_MOCK ? {} : { modelValue: activeTab }"
      @update:model-value="activeTab = $event"
    >
      <el-tab-pane v-if="!WORKBENCH_MOCK" label="Channel Quality" name="channel">
        <div class="channel-window-bar">
          <DataSourceBadge :state="channelSource" />
          <el-segmented v-model="channelWindow" :options="['1 h', '24 h', '7 d']" />
        </div>

        <p v-if="channelSource !== 'valid'" class="source-empty">— · 采集质量数据不可用</p>
        <div v-else class="metric-grid clickable-metrics">
          <el-card
            v-for="metric in channelSummary"
            :key="metric.key"
            shadow="never"
            @click="openChannelMetric(metric)"
          >
            <span>{{ metric.label }}</span
            ><b>{{ metric.value }}</b
            ><small>{{ channelWindow }}</small>
          </el-card>
        </div>

        <section class="quality-section">
          <div class="section-head acquisition-head">
            <div>
              <h2>Acquisition Channels <DataSourceBadge :state="channelSource" /></h2>
              <p>设备采集通道当前状态；详情通过 Communication Events 查看。</p>
            </div>
            <div class="channel-check-panel">
              <div class="channel-check-actions">
                <div class="auto-check-group">
                  <span class="auto-check-label">Auto Check</span>
                  <el-switch v-model="autoCheck" />
                  <el-select
                    v-model="checkInterval"
                    :disabled="!autoCheck"
                    aria-label="Auto check interval"
                  >
                    <el-option :value="10" label="10 s" />
                    <el-option :value="30" label="30 s" />
                    <el-option :value="60" label="1 min" />
                  </el-select>
                </div>
                <el-button type="primary" :loading="checking" @click="runCheck">Check</el-button>
              </div>
              <span class="last-check">Last check: {{ lastChecked }}</span>
            </div>
          </div>

          <el-card shadow="never">
            <el-table :data="channelSource === 'valid' ? pagedAcquisitionChannels : []">
              <el-table-column prop="object" label="Device" min-width="130" />
              <el-table-column v-if="!isMobile" prop="protocol" label="Protocol" width="100" />
              <el-table-column label="State" width="110"
                ><template #default="{ row }"
                  ><el-tag :type="stateType(row.state)">{{ row.state }}</el-tag></template
                ></el-table-column
              >
              <el-table-column v-if="!isTablet" prop="target" label="Target" min-width="150" />
              <el-table-column prop="latency" label="Latency" width="90" />
              <el-table-column v-if="!isTablet" prop="timeouts" label="Timeouts" width="90" />
              <el-table-column v-if="!isTablet" prop="reconnects" label="Reconnects" width="100" />
              <el-table-column
                prop="issue"
                label="Current Issue"
                min-width="180"
                show-overflow-tooltip
              />
            </el-table>
            <div v-if="acquisitionChannelCount > acquisitionPageSize" class="pagination">
              <el-pagination
                v-model:current-page="acquisitionPage"
                v-model:page-size="acquisitionPageSize"
                :page-sizes="[20, 50, 100]"
                :total="acquisitionChannelCount"
                :layout="isMobile ? 'prev, pager, next' : 'total, sizes, prev, pager, next'"
              />
            </div>
          </el-card>
        </section>

        <section class="quality-section">
          <div class="section-head">
            <div>
              <h2>Delivery Channels <DataSourceBadge :state="channelSource" /></h2>
              <p>Sink 交付通道当前状态。</p>
            </div>
          </div>
          <el-card shadow="never">
            <el-table :data="channelSource === 'valid' ? deliveryChannelRows : []">
              <el-table-column prop="object" label="Sink" min-width="130" />
              <el-table-column prop="protocol" label="Type" width="110" />
              <el-table-column label="State" width="110"
                ><template #default="{ row }"
                  ><el-tag :type="stateType(row.state)">{{ row.state }}</el-tag></template
                ></el-table-column
              >
              <el-table-column
                v-if="!isMobile"
                prop="target"
                label="Target"
                min-width="220"
                show-overflow-tooltip
              />
              <el-table-column prop="latency" label="Latency" width="90" />
              <el-table-column
                prop="issue"
                label="Current Issue"
                min-width="160"
                show-overflow-tooltip
              />
            </el-table>
          </el-card>
        </section>

        <section class="quality-section">
          <div class="section-head">
            <div>
              <h2>Communication Events <DataSourceBadge :state="channelSource" /></h2>
              <p>连接中断、恢复、超时和退化事件。点击事件查看时间与错误信息。</p>
            </div>
          </div>
          <el-card shadow="never">
            <el-table
              :data="channelSource === 'valid' ? pagedCommunicationEvents : []"
              @row-click="openEvent"
              class="clickable-table"
            >
              <el-table-column prop="time" label="Time" min-width="165" />
              <el-table-column prop="object" label="Object" min-width="130" />
              <el-table-column prop="event" label="Event" min-width="150" />
              <el-table-column label="State" width="105"
                ><template #default="{ row }"
                  ><el-tag :type="stateType(row.state)">{{ row.state }}</el-tag></template
                ></el-table-column
              >
              <el-table-column
                prop="error"
                label="Error / Evidence"
                min-width="240"
                show-overflow-tooltip
              />
            </el-table>
            <div v-if="communicationEvents.length > eventPageSize" class="pagination">
              <el-pagination
                v-model:current-page="eventPage"
                v-model:page-size="eventPageSize"
                :page-sizes="[50, 100, 200]"
                :total="communicationEvents.length"
                :layout="isMobile ? 'prev, pager, next' : 'total, sizes, prev, pager, next'"
              />
            </div>
          </el-card>
        </section>
      </el-tab-pane>

      <component
        :is="WORKBENCH_MOCK ? 'section' : ElTabPane"
        v-bind="WORKBENCH_MOCK ? {} : { label: 'Data Quality', name: 'data' }"
      >
        <div class="quality-toolbar">
          <div>
            <h2 :class="{ 'app-panel-title': WORKBENCH_MOCK }">
              {{ localized('Data Quality', '质量指标') }} <DataSourceBadge :state="dataSource" />
            </h2>
            <p>
              {{
                localized(
                  '点击指标查看受影响的 Task / Device / Point 以及错误信息。',
                  '点击指标，查看受影响的任务、设备、测点以及错误详情。',
                )
              }}
            </p>
          </div>
          <el-segmented
            v-model="dataWindow"
            :options="qualityWindows"
            aria-label="数据质量时间范围"
          />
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
              <h2 :class="{ 'app-panel-title': WORKBENCH_MOCK }">
                {{ localized('Quality Dimensions', '质量维度') }}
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
                    WORKBENCH_MOCK ? (dimensionsText[row.key] ?? row.dimension) : row.dimension
                  }}</span>
                  <el-tooltip v-if="dimensionInfo[row.key]" placement="top" :show-after="150">
                    <template #content>
                      <div class="dimension-help">
                        <div>
                          <b>{{ localized('Definition', '定义') }}</b
                          >：{{ dimensionInfo[row.key].definition }}
                        </div>
                        <div>
                          <b>{{ localized('Method', '计算方法') }}</b
                          >：{{ dimensionInfo[row.key].method }}
                        </div>
                        <div>
                          <b>{{ localized('Threshold', '判定阈值') }}</b
                          >：{{ dimensionInfo[row.key].threshold }}
                        </div>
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
              <h2 :class="{ 'app-panel-title': WORKBENCH_MOCK }">
                {{ localized('Active Data Issues', '当前数据问题') }}
                <DataSourceBadge :state="dataSource" />
              </h2>
              <p>当前未恢复的问题直接展示。</p>
            </div>
          </div>
          <el-card shadow="never">
            <el-table :data="dataSource === 'valid' ? activeIssues : []">
              <el-table-column :label="localized('Level', '级别')" width="90"
                ><template #default="{ row }"
                  ><el-tag :type="stateType(row.level)">{{
                    localValue(row.level, statusText)
                  }}</el-tag></template
                ></el-table-column
              >
              <el-table-column prop="object" :label="localized('Object', '对象')" min-width="140" />
              <el-table-column
                v-if="!isMobile"
                prop="kind"
                :label="localized('Type', '类型')"
                width="90"
              >
                <template #default="{ row }">{{ localValue(row.kind, objectText) }}</template>
              </el-table-column>
              <el-table-column
                prop="dimension"
                :label="localized('Dimension', '质量维度')"
                min-width="120"
              >
                <template #default="{ row }">{{
                  localValue(row.dimension, dimensionsText)
                }}</template>
              </el-table-column>
              <el-table-column prop="issue" :label="localized('Issue', '问题')" min-width="180" />
              <el-table-column
                v-if="!isTablet"
                prop="duration"
                :label="localized('Duration', '持续时间')"
                width="100"
              />
              <el-table-column
                prop="error"
                :label="localized('Last Error', '最近错误')"
                min-width="220"
                show-overflow-tooltip
              />
            </el-table>
          </el-card>
        </section>
      </component>
    </component>

    <el-drawer
      v-model="drawerOpen"
      :title="drawer?.title || localized('Quality Detail', '数据质量详情')"
      :size="isMobile ? '100%' : 'min(var(--app-drawer-width-md), 86vw)'"
      append-to-body
    >
      <template v-if="drawer">
        <p class="drawer-subtitle">{{ drawer.subtitle }}</p>

        <section v-if="drawer.distribution.length" class="drawer-section">
          <h3>{{ localized('Distribution', '分布') }}</h3>
          <div ref="chartEl" class="distribution-chart"></div>
        </section>

        <section v-if="drawer.kind === 'dimension'" class="drawer-section">
          <h3>{{ localized('Problem Objects', '问题对象') }}</h3>
          <el-table
            :data="pagedDrawerProblems"
            :empty-text="localized('No degraded objects', '暂无问题对象')"
          >
            <el-table-column prop="object" :label="localized('Object', '对象')" min-width="160" />
            <el-table-column prop="kind" :label="localized('Type', '类型')" width="90" />
            <el-table-column prop="metric" :label="localized('Metric', '指标')" min-width="130" />
            <el-table-column
              v-if="!isMobile"
              prop="expected"
              :label="localized('Expected', '预期')"
              min-width="130"
            />
            <el-table-column :label="localized('State', '状态')" width="100"
              ><template #default="{ row }"
                ><el-tag :type="stateType(row.state)">{{
                  localValue(row.state, statusText)
                }}</el-tag></template
              ></el-table-column
            >
            <el-table-column
              prop="error"
              :label="localized('Error', '错误')"
              min-width="180"
              show-overflow-tooltip
            />
          </el-table>
          <div v-if="drawer.problems.length > drawerPageSizes.problems" class="pagination">
            <el-pagination
              v-model:current-page="drawerPages.problems"
              v-model:page-size="drawerPageSizes.problems"
              :page-sizes="[10, 20, 50]"
              :total="drawer.problems.length"
              :layout="isMobile ? 'prev, pager, next' : 'total, sizes, prev, pager, next'"
            />
          </div>
        </section>

        <section v-if="drawer.tasks.length" class="drawer-section">
          <h3>{{ localized('Affected Tasks', '受影响任务') }}</h3>
          <el-table :data="pagedDrawerTasks"
            ><el-table-column
              v-for="key in Object.keys(drawer.tasks[0] || {})"
              :key="key"
              :prop="key"
              :label="key"
              min-width="130"
          /></el-table>
          <div v-if="drawer.tasks.length > drawerPageSizes.tasks" class="pagination">
            <el-pagination
              v-model:current-page="drawerPages.tasks"
              v-model:page-size="drawerPageSizes.tasks"
              :page-sizes="[10, 20, 50]"
              :total="drawer.tasks.length"
              :layout="isMobile ? 'prev, pager, next' : 'total, sizes, prev, pager, next'"
            />
          </div>
        </section>

        <section v-if="drawer.devices.length" class="drawer-section">
          <h3>{{ localized('Affected Devices / Objects', '受影响设备或对象') }}</h3>
          <el-table :data="pagedDrawerDevices"
            ><el-table-column
              v-for="key in Object.keys(drawer.devices[0] || {})"
              :key="key"
              :prop="key"
              :label="key"
              min-width="130"
          /></el-table>
          <div v-if="drawer.devices.length > drawerPageSizes.devices" class="pagination">
            <el-pagination
              v-model:current-page="drawerPages.devices"
              v-model:page-size="drawerPageSizes.devices"
              :page-sizes="[10, 20, 50]"
              :total="drawer.devices.length"
              :layout="isMobile ? 'prev, pager, next' : 'total, sizes, prev, pager, next'"
            />
          </div>
        </section>

        <section v-if="drawer.errors.length" class="drawer-section">
          <h3>{{ localized('Errors / Evidence', '错误与依据') }}</h3>
          <el-table :data="pagedDrawerErrors"
            ><el-table-column
              v-for="key in Object.keys(drawer.errors[0] || {})"
              :key="key"
              :prop="key"
              :label="key"
              min-width="150"
          /></el-table>
          <div v-if="drawer.errors.length > drawerPageSizes.errors" class="pagination">
            <el-pagination
              v-model:current-page="drawerPages.errors"
              v-model:page-size="drawerPageSizes.errors"
              :page-sizes="[10, 20, 50]"
              :total="drawer.errors.length"
              :layout="isMobile ? 'prev, pager, next' : 'total, sizes, prev, pager, next'"
            />
          </div>
        </section>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.quality-mock {
  container-type: inline-size;
}
.quality-mock .quality-toolbar,
.quality-mock .section-head {
  gap: var(--app-space-2);
  margin-block-end: var(--app-space-2);
}
.quality-mock .quality-toolbar .app-panel-title,
.quality-mock .section-head .app-panel-title {
  font-size: var(--app-font-panel-title);
}
.quality-mock .quality-toolbar p,
.quality-mock .section-head p,
.quality-mock .dimension-detail,
.quality-mock .metric-grid small {
  font-size: var(--app-font-label);
  line-height: var(--app-line-height-compact);
}
.quality-mock .quality-section {
  margin-block-start: var(--app-space-3);
}
.quality-mock .metric-grid,
.quality-mock .dimension-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--app-space-2);
  margin-block-end: 0;
}
.quality-mock .metric-grid :deep(.el-card__body),
.quality-mock .dimension-card :deep(.el-card__body) {
  gap: var(--app-space-1);
  padding: var(--app-space-2) var(--app-space-3);
}
.quality-mock .dimension-head {
  flex-wrap: wrap;
}
.quality-mock .metric-grid b {
  line-height: var(--app-line-height-compact);
}
.quality-mock .quality-section :deep(.el-table) {
  --el-table-row-hover-bg-color: var(--app-bg-subtle);
}
@container (min-width: 54rem) {
  .quality-mock .metric-grid,
  .quality-mock .dimension-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
@container (max-width: 28rem) {
  .quality-mock .metric-grid,
  .quality-mock .dimension-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.source-empty {
  padding: var(--app-space-3);
  color: var(--app-text-muted);
}
.channel-window-bar {
  display: flex;
  align-items: center;
  margin-bottom: var(--app-space-4);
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
