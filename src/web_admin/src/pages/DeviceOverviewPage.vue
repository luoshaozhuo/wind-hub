<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { feedback } from '../composables/feedback'
import { confirmAction } from '../composables/useEditGuard'
import { formatTimestamp } from '../utils/format'
import { Grid, Lightning, Odometer, WindPower } from '@element-plus/icons-vue'
import { WORKBENCH_MOCK } from '../api/workbench'
import { applyEnergyOperation, settleEnergyRestarts } from '../mocks/energyConsole'
import { extendOverviewDemoFrame, overviewDemoFleetForSession } from '../mocks/deviceOverviewFleet'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import DeviceEventSummary from '../components/workbench/DeviceEventSummary.vue'
import DeviceStatusGrid from '../components/workbench/DeviceStatusGrid.vue'
import DeviceOverviewDrawer from '../components/workbench/DeviceOverviewDrawer.vue'
import TurbineMultiAxisTrend from '../components/workbench/TurbineMultiAxisTrend.vue'
import type { TurbineTrendSeries } from '../domain/turbineScope'
import { useEnergyWorkbench } from '../composables/useWorkbench'
import { energyStrategies } from '../domain/workbench'
import type { EnergyOperation } from '../domain/workbench'
import {
  energyWindow,
  sampleEnergyFrame,
  type EnergyOverviewMinutes,
} from '../domain/energyTelemetry'
import {
  deviceMonitorWindow,
  latestOutstandingEvents,
  type DeviceMonitorEvent,
  summarizeEquipment,
  withDemoGridRequests,
} from '../domain/deviceOverview'

const props = defineProps<{ farm: string; seeded: boolean }>()
const { data, error, loading, operate } = useEnergyWorkbench(props.farm, () => props.seeded)
const drawerOpen = ref(false)
const selected = ref('')
const confirming = ref(false)
const busy = computed(() => loading.value || confirming.value)
const initialAt = computed(() => data.value?.telemetry.initial.at)
const demoFleet = computed(() =>
  WORKBENCH_MOCK && props.seeded && initialAt.value != null
    ? reactive(overviewDemoFleetForSession(props.farm, initialAt.value))
    : null,
)
const units = computed(() => [...(data.value?.devices ?? []), ...(demoFleet.value?.devices ?? [])])
const device = computed(() => units.value.find(({ id }) => id === selected.value))
const isDemoExtension = computed(() =>
  demoFleet.value?.devices.some(({ id }) => id === selected.value),
)
const now = ref(Date.now())
let ticker: number | undefined
onMounted(() => {
  ticker = window.setInterval(() => {
    const at = Date.now()
    if (demoFleet.value) settleEnergyRestarts(demoFleet.value, at)
    now.value = at
  }, 1000)
})
onBeforeUnmount(() => {
  if (ticker !== undefined) window.clearInterval(ticker)
})
const chartEnd = computed(() => Math.floor(now.value / 1000) * 1000)
const snapshot = computed(() =>
  data.value
    ? extendOverviewDemoFrame(
        sampleEnergyFrame(data.value.telemetry, chartEnd.value),
        demoFleet.value,
      )
    : null,
)
const chartSlot = ref<HTMLElement>()
const chartViewportHeight = ref<number>()
watch(
  chartSlot,
  (element, _, cleanup) => {
    if (!element) return
    const measure = () => {
      const height = Math.floor(element.clientHeight) - 2
      chartViewportHeight.value = height > 0 ? height : undefined
    }
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    cleanup(() => observer.disconnect())
  },
  { flush: 'post' },
)
const overview = computed(() => summarizeEquipment(units.value, snapshot.value))
const outstanding = computed(() => latestOutstandingEvents(units.value))
const minutes = ref<EnergyOverviewMinutes>(30)
const periods = [
  { value: 10, label: '10 分钟' },
  { value: 30, label: '30 分钟' },
  { value: 60, label: '1 小时' },
  { value: 1440, label: '24 小时' },
]
const trendLabels = [
  { id: 'gridP', label: '并网有功', unit: 'kW', index: 0 },
  { id: 'gridQ', label: '并网无功', unit: 'kvar', index: 1 },
  { id: 'wind', label: '机舱风速中位数', unit: 'm/s', index: 2 },
  { id: 'agc', label: 'AGC 指令', unit: 'kW', index: 4, axisGroup: 'gridP', dashed: true },
  { id: 'avc', label: 'AVC 指令', unit: 'kvar', index: 5, axisGroup: 'gridQ', dashed: true },
]
const trendExtent = computed(() => ({
  from: chartEnd.value - minutes.value * 60_000,
  to: chartEnd.value,
}))
const farmFrames = computed(() =>
  data.value
    ? withDemoGridRequests(
        energyWindow(data.value.telemetry, chartEnd.value, minutes.value).map((frame) =>
          extendOverviewDemoFrame(frame, demoFleet.value),
        ),
      )
    : [],
)
const trendSeries = computed((): TurbineTrendSeries[] =>
  trendLabels.map((metric) => ({
    pointId: metric.id,
    unit: metric.unit,
    axisGroup: metric.axisGroup ?? metric.id,
    dashed: metric.dashed,
    data: farmFrames.value.map(({ at, farm }) => [at, farm[metric.index] ?? null]),
  })),
)
const deviceFrames = computed(() =>
  drawerOpen.value && device.value && data.value
    ? deviceMonitorWindow(
        isDemoExtension.value && demoFleet.value ? demoFleet.value.telemetry : data.value.telemetry,
        device.value.id,
        chartEnd.value,
        device.value,
      )
    : [],
)
const gridMode = computed(() => {
  if (!data.value) return '—'
  if (!data.value.automatic) return '手动'
  return (
    energyStrategies
      .filter(({ id }) => data.value?.strategies[id])
      .map(({ label }) => label)
      .join(' / ') || '自动投入'
  )
})
const numbers = new Intl.NumberFormat('zh-CN', {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
})
const show = (value: number | null | undefined) => (value == null ? '—' : numbers.format(value))
function openDevice(id: string) {
  selected.value = id
  drawerOpen.value = true
}
async function submit(operation: EnergyOperation, label: string) {
  if (busy.value || !WORKBENCH_MOCK || !props.seeded || !data.value) return
  const farm = props.farm
  confirming.value = true
  try {
    await confirmAction(label + '？仅改变 Mock 状态，不连接设备。', '确认模拟操作', {
      type: 'warning',
      confirmButtonText: '确认',
      cancelButtonText: '取消',
    })
  } catch {
    return
  } finally {
    confirming.value = false
  }
  if (props.farm !== farm || !props.seeded || !data.value || !('device' in operation)) return
  const unit = units.value.find(({ id }) => id === operation.device)
  if (!unit?.communicating) return
  runDeviceOperation(operation)
}
function runDeviceOperation(operation: Extract<EnergyOperation, { device: string }>) {
  const onSuccess = () =>
    feedback.success(
      operation.action === 'restart-unit'
        ? '模拟重启已开始'
        : operation.action === 'acknowledge-device-alarm'
          ? '已确认告警'
          : '模拟操作完成',
    )
  const demo = demoFleet.value
  if (demo?.devices.some(({ id }) => id === operation.device)) {
    const failure = applyEnergyOperation(demo, operation)
    if (failure) feedback.error(failure.message)
    else onSuccess()
  } else {
    operate(operation, { onSuccess })
  }
}
function acknowledgeAlarm(event: DeviceMonitorEvent) {
  if (busy.value || !WORKBENCH_MOCK || !props.seeded || !data.value || event.level !== 'warning')
    return
  runDeviceOperation({
    action: 'acknowledge-device-alarm',
    device: event.device,
    eventId: event.id,
    at: event.at,
  })
}
</script>

<template>
  <section class="workbench-stack admin-compact-stack equipment-overview">
    <div class="equipment-stage" :class="{ 'equipment-stage-ready': seeded && data }">
      <WorkbenchHeader compact title="设备总览"
        ><template #actions
          ><span class="app-caption"
            >{{ farm }}
            <template v-if="data"> · 刷新时间 {{ formatTimestamp(new Date(now)) }}</template></span
          ></template
        ></WorkbenchHeader
      >
      <el-alert v-if="error" :title="error.message" type="error" :closable="false" />
      <el-empty
        v-if="!seeded"
        :description="farm ? '当前风场暂无设备监控演示数据' : '请先在基本配置中选择风场'"
      />
      <template v-else-if="data">
        <div class="equipment-metrics" aria-label="全场状态摘要">
          <WorkbenchPanel compact title="并网运行" class="equipment-kpi-card">
            <template #title>
              <span class="equipment-summary-title">
                <el-icon class="equipment-summary-icon" aria-hidden="true"><Odometer /></el-icon>
                并网运行
              </span>
            </template>
            <template #actions>
              <div class="equipment-mode">
                <span class="app-caption">控制模式</span>
                <el-tag
                  size="small"
                  effect="plain"
                  :type="data.automatic ? 'primary' : 'info'"
                  class="equipment-mode-state"
                >
                  {{ gridMode }}
                </el-tag>
              </div>
            </template>
            <dl class="equipment-kpis">
              <div class="equipment-kpi">
                <dt>
                  <el-icon aria-hidden="true"><Lightning /></el-icon> 并网功率
                </dt>
                <dd>
                  <span>有功</span>
                  <span class="equipment-value"
                    ><strong class="equipment-number">{{ show(snapshot?.farm[0]) }}</strong
                    ><small>kW</small></span
                  >
                </dd>
                <dd>
                  <span>无功</span>
                  <span class="equipment-value"
                    ><strong>{{ show(snapshot?.farm[1]) }}</strong
                    ><small>kvar</small></span
                  >
                </dd>
              </div>
              <div class="equipment-kpi">
                <dt>
                  <el-icon aria-hidden="true"><Grid /></el-icon> 机组接入
                </dt>
                <dd>
                  <span>并网设备</span>
                  <strong class="equipment-number"
                    >{{ overview.connected }} / {{ overview.total }}</strong
                  >
                </dd>
                <dd>
                  <span>通信正常</span>
                  <strong>{{ overview.online }} / {{ overview.total }}</strong>
                </dd>
              </div>
              <div class="equipment-kpi">
                <dt>
                  <el-icon aria-hidden="true"><WindPower /></el-icon> 全场风速中位数
                </dt>
                <dd class="equipment-wind">
                  <strong>{{ show(overview.wind[2]) }}</strong> <small>m/s</small>
                </dd>
                <dd class="equipment-quartiles">
                  <span class="equipment-value"
                    ><span>P25</span><strong>{{ show(overview.wind[1]) }}</strong></span
                  >
                  <span class="equipment-value"
                    ><span>P75</span><strong>{{ show(overview.wind[3]) }}</strong></span
                  >
                </dd>
              </div>
            </dl>
          </WorkbenchPanel>
          <DeviceEventSummary
            :faults="outstanding.faults"
            :alarms="outstanding.alarms"
            :busy="busy"
            @acknowledge="acknowledgeAlarm"
          />
        </div>
        <div class="equipment-live-row">
          <WorkbenchPanel
            compact
            title="全场并网趋势"
            class="equipment-live-card"
            body-class="equipment-live-body"
          >
            <template #actions>
              <el-segmented
                v-model="minutes"
                size="small"
                :options="periods"
                aria-label="并网趋势时长"
              />
            </template>
            <div ref="chartSlot" class="equipment-chart-slot">
              <TurbineMultiAxisTrend
                class="equipment-chart-fit"
                :viewport-height="chartViewportHeight"
                device="全场"
                :preference="farm + ':overview-trend'"
                :series="trendSeries"
                :extent="trendExtent"
                :legend-items="trendLabels"
                chart-label="全场并网趋势 · 共享时间轴"
                omit-title
              />
            </div>
          </WorkbenchPanel>
          <DeviceStatusGrid
            class="equipment-live-card"
            :units="units"
            :suspended="drawerOpen"
            :frame="snapshot"
            :initial-at="data.telemetry.initial.at"
            @select="openDevice"
          />
        </div>
      </template>
      <el-skeleton v-else-if="loading" :rows="5" animated />
    </div>
    <template v-if="seeded && data">
      <DeviceOverviewDrawer
        v-model="drawerOpen"
        :farm="farm"
        :unit="device"
        :frames="deviceFrames"
        :live-frame="snapshot"
        :busy="busy"
        @operation="submit"
      />
    </template>
  </section>
</template>

<style scoped>
.equipment-overview {
  container-type: inline-size;
}
.equipment-stage {
  display: flex;
  flex-direction: column;
  gap: var(--app-space-3);
  min-width: 0;
}
.equipment-stage-ready .equipment-live-row {
  flex: 1 0 auto;
}
.equipment-live-card {
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.equipment-live-card :deep(.equipment-live-body) {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}
.equipment-chart-slot {
  position: relative;
  flex: 1;
  min-block-size: var(--app-chart-height-lg);
}
.equipment-chart-fit {
  position: absolute;
  inset: 0;
}
.equipment-live-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--app-space-3);
}
.equipment-live-row > * {
  min-width: 0;
}
@container (min-width: 55rem) {
  .equipment-stage-ready {
    min-block-size: calc(
      100dvh - var(--app-header-height) - var(--app-page-padding) - var(--app-space-3)
    );
  }
  .equipment-live-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.equipment-metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--app-space-3);
}
.equipment-kpi-card {
  min-width: 0;
}
.equipment-summary-title {
  display: inline-flex;
  align-items: center;
  gap: var(--app-space-2);
}
.equipment-summary-icon {
  box-sizing: content-box;
  flex: none;
  padding: var(--app-space-1);
  color: var(--app-status-info);
  background: var(--el-color-primary-light-9);
  border-radius: var(--app-control-radius);
}
.equipment-mode {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-1) var(--app-space-2);
}
.equipment-mode-state {
  max-width: 100%;
  height: auto;
  min-height: var(--el-component-size-small);
  white-space: normal;
  overflow-wrap: anywhere;
}
.equipment-kpis {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr) minmax(0, 1fr);
  margin: 0;
  border-radius: var(--app-control-radius);
  background: var(--app-bg-subtle);
}
.equipment-kpi {
  min-width: 0;
  padding: var(--app-space-2) var(--app-space-3);
  font-variant-numeric: tabular-nums;
}
.equipment-kpi + .equipment-kpi {
  border-inline-start: var(--app-line-thin) var(--app-border-soft);
}
.equipment-kpi dt {
  display: flex;
  align-items: center;
  gap: var(--app-space-1);
  margin-block-end: var(--app-space-2);
  color: var(--app-text-secondary);
  font-size: var(--app-font-label);
  font-weight: var(--app-font-weight-medium);
}
.equipment-kpi dt .el-icon {
  flex: none;
  color: var(--app-status-info);
}
.equipment-kpi dd,
.equipment-value {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0 var(--app-space-1);
}
.equipment-kpi dd {
  margin: 0;
  color: var(--app-text-primary);
  font-size: var(--app-font-body);
}
.equipment-kpi dd + dd {
  margin-block-start: var(--app-space-1);
}
.equipment-kpi dd strong {
  color: var(--app-text-primary);
  font-weight: var(--app-font-weight-semibold);
}
.equipment-kpi dd > span,
.equipment-kpi small {
  color: var(--app-text-secondary);
  font-size: var(--app-font-caption);
}
.equipment-number,
.equipment-wind > strong {
  font-size: var(--app-font-section-title);
  font-weight: var(--app-font-weight-semibold);
  overflow-wrap: anywhere;
}
.equipment-kpi .equipment-quartiles {
  column-gap: var(--app-space-2);
}
.equipment-quartiles span {
  white-space: nowrap;
}
@container (max-width: 50rem) {
  .equipment-metrics {
    grid-template-columns: minmax(0, 1fr);
  }
}
@container (max-width: 25rem) {
  .equipment-kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .equipment-kpi:last-child {
    grid-column: 1 / -1;
    border-inline-start: 0;
    border-block-start: var(--app-line-thin) var(--app-border-soft);
  }
}
</style>
