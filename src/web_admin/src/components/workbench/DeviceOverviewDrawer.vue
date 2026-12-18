<script setup lang="ts">
import DeviceEventHistory from './DeviceEventHistory.vue'
import { computed, ref, watch } from 'vue'
import type { EChartsOption } from 'echarts'
import { energyUnitTargetLimits } from '../../domain/workbench'
import type { MonitorOperation, CommandResult, MonitorSnapshot } from '../../api/deviceOverview'
import type { EnergyDevice } from '../../domain/workbench'
import {
  deviceAngleLimits,
  deviceMetrics as metrics,
  deviceControlMode,
  deviceControlReachable,
  recentDeviceEvents,
  deviceControlModes,
  deviceTileSnapshot,
  type DeviceMonitorFrame,
} from '../../domain/deviceOverview'
import type { EnergyFrame } from '../../domain/energyTelemetry'
import { formatMeasurement, formatTimestamp } from '../../utils/format'
import {
  baseChartOption,
  waveformLine,
  workbenchTrendPalette,
  workbenchTrendLanes,
  workbenchLaneTooltip,
  workbenchYGradient,
  workbenchTrendLegend,
} from '../../utils/chartTheme'
import WorkbenchChart from './WorkbenchChart.vue'
import { useTrendPreference } from '../../composables/useTrendPreference'

const props = defineProps<{
  modelValue: boolean
  farm: string
  unit?: EnergyDevice
  frames: readonly DeviceMonitorFrame[]
  liveFrame?: EnergyFrame | null
  busy: boolean
  readOnly?: boolean
  permissions?: MonitorSnapshot['operations'][string]
  result?: CommandResult
  pendingCommand?: string
}>()
const emit = defineEmits<{
  'update:modelValue': [open: boolean]
  acknowledge: [event: import('../../domain/deviceOverview').DeviceMonitorEvent]
  reconcile: []
  operation: [value: MonitorOperation, label: string]
}>()

const selected = useTrendPreference(
  () => JSON.stringify([props.farm, 'device-drawer', props.unit?.id]),
  metrics.map(({ key }) => key),
  ['powerKw', 'pitchDeg', 'yawDeg', 'windSpeed'],
)
const limit = ref<number>()
const axes = [
  { key: 'pitch', label: '桨距角' },
  { key: 'yaw', label: '偏航角' },
] as const
const angles = ref<{ pitch?: number; yaw?: number }>({})
const online = computed(() => props.unit?.communicating === true)
const restarting = computed(() => props.unit?.monitor.restartAt != null)
const mode = computed(() => (props.unit ? deviceControlMode(props.unit) : undefined))
const canSwitchMode = computed(
  () =>
    !props.busy && !props.pendingCommand && !props.readOnly && deviceControlReachable(props.unit),
)
const canOperate = computed(() => canSwitchMode.value && mode.value !== 'local')
const activeMetrics = computed(() => metrics.filter(({ key }) => selected.value.includes(key)))
const unitReading = computed(() => props.unit && deviceTileSnapshot(props.unit, props.liveFrame))
const latest = computed(() => props.frames[props.frames.length - 1])
const recentEvents = computed(() => recentDeviceEvents(props.unit?.monitor.alarms ?? []))
const eventGroups = [
  { key: 'alarms', label: '最近告警', empty: '暂无告警记录' },
  { key: 'faults', label: '最新故障', empty: '暂无故障记录' },
] as const
const summaryReadings = computed<{ label: string; value: string; unit?: string }[]>(() => {
  const unit = props.unit
  if (!unit) return []
  const live = unitReading.value
  const current = latest.value
  const modeLabel = deviceControlModes.find(({ id }) => id === mode.value)?.label
  const reading = (label: string, value: number | null | undefined, unit: string) => ({
    label,
    value: formatMeasurement(value),
    unit: value == null ? undefined : unit,
  })
  return [
    { label: '机组型号', value: unit.model },
    { label: '分组', value: unit.group },
    reading('额定功率', unit.ratedKw, 'kW'),
    { label: '控制模式', value: online.value ? (modeLabel ?? '—') : '—' },
    reading('实测有功', live?.actual, 'kW'),
    reading('实测无功', current?.reactiveKvar, 'kvar'),
    live?.limit === null
      ? { label: '限功率', value: '不限' }
      : reading('限功率', live?.limit, 'kW'),
    reading('理论有功（估算）', live?.theoretical, 'kW'),
    reading('机舱风速', current?.windSpeed, 'm/s'),
    reading('叶轮转速', current?.rotorRpm, 'rpm'),
    reading('偏航角', current?.yawDeg, '°'),
    reading('叶片 1 桨距角', current?.pitchDeg, '°'),
    reading('叶片 2 桨距角', current?.blade2Deg, '°'),
    reading('叶片 3 桨距角', current?.blade3Deg, '°'),
    reading('变流器冷却水温', current?.coolantC, '°C'),
    reading('机舱振动加速度', current?.vibrationMs2, 'm/s²'),
  ]
})
const blockedReason = computed(() => {
  if (props.pendingCommand) return '原指令结果待核对'
  if (!props.permissions || !Object.keys(props.permissions).length) return '无可用的控制操作'
  if (props.readOnly) return '当前数据只读，无法下发操作'
  if (!online.value) return '通信中断，操作不可用'
  if (restarting.value) return '重启中'
  if (mode.value === 'local') return '就地控制，远程操作已锁定'
  return ''
})

watch(
  [
    () => props.modelValue,
    () => props.farm,
    () => props.unit?.id,
    mode,
    online,
    restarting,
    () => props.unit?.monitor.running,
    () => props.readOnly,
  ],
  () => {
    limit.value = undefined
    angles.value = {}
  },
  { flush: 'sync' },
)

const inRange = (value: number | undefined, range: { min: number; max: number }): value is number =>
  value !== undefined && Number.isFinite(value) && value >= range.min && value <= range.max

function request(operation: MonitorOperation, message: string) {
  if (canOperate.value && props.unit) emit('operation', operation, props.unit.id + '：' + message)
}
function setMode(value: unknown) {
  const next = deviceControlModes.find(({ id }) => id === value)
  if (canSwitchMode.value && props.unit && next && next.id !== mode.value)
    emit(
      'operation',
      { action: 'set-device-control-mode', device: props.unit.id, mode: next.id },
      props.unit.id + '：切换至' + next.label,
    )
}
function restart() {
  if (props.unit?.monitor.running)
    request({ action: 'restart-unit', device: props.unit.id }, '重启机组')
}
function setRunning(running: boolean) {
  if (props.unit)
    request(
      { action: 'set-unit-running', device: props.unit.id, running },
      running ? '启动机组' : '停止机组',
    )
}
function setLimit(limitKw: number | null | undefined) {
  if (props.unit && (limitKw === null || inRange(limitKw, energyUnitTargetLimits.P)))
    request(
      { action: 'set-unit-limit', device: props.unit.id, limitKw },
      limitKw === null ? '解除限功率' : '限功率 ' + limitKw + ' kW',
    )
}
const canSetAngle = computed(
  () => canOperate.value && mode.value === 'central' && !props.unit?.monitor.running,
)
function setAngle(axis: 'pitch' | 'yaw') {
  const degrees = angles.value[axis]
  if (props.unit && canSetAngle.value && inRange(degrees, deviceAngleLimits[axis]))
    request(
      { action: 'set-unit-angle', device: props.unit.id, axis, degrees },
      (axis === 'pitch' ? '变桨至 ' : '偏航至 ') + degrees + '°',
    )
}

const lanePlotHeight = 44
const laneGap = 25
const chartTop = computed(() =>
  activeMetrics.value.length <= 4 ? 35 : activeMetrics.value.length <= 7 ? 67 : 90,
)
const chartHeight = computed(
  () => chartTop.value + 24 + Math.max(1, activeMetrics.value.length) * (lanePlotHeight + laneGap),
)
const option = computed<EChartsOption>(() => {
  const base = baseChartOption()
  const palette = workbenchTrendPalette(metrics.length)
  const axes = activeMetrics.value
  const start = props.frames[0]?.at
  const end = props.frames[props.frames.length - 1]?.at
  const colors = palette
  const activeSeries = axes.map((metric) => ({
    ...metric,
    color: colors[metrics.findIndex(({ key }) => key === metric.key)]!,
    data: props.frames.map((frame) => [frame.at, frame[metric.key] ?? null]),
  }))
  return {
    ...base,
    legend: workbenchTrendLegend(base.textStyle),
    tooltip: workbenchLaneTooltip(activeSeries.map(({ unit }) => unit)),
    ...workbenchTrendLanes(activeSeries, {
      top: chartTop.value,
      laneGap,
      height: chartHeight.value,
      from: start,
      to: end === start && end !== undefined ? end + 1000 : end,
      format: '{HH}:{mm}',
    }),
    visualMap: activeSeries.map(({ color, data }, i) => workbenchYGradient(i, color, data)),
    series: activeSeries.map(({ key, label, unit, color, data }, i) => {
      const index = metrics.findIndex((metric) => metric.key === key)
      return {
        ...waveformLine,
        name: label,
        xAxisIndex: i,
        yAxisIndex: i,
        showSymbol: false,
        itemStyle: { color },
        lineStyle: {
          type: index % 3 === 0 ? 'solid' : index % 3 === 1 ? 'dashed' : 'dotted',
        },
        tooltip: {
          valueFormatter: (value) => (typeof value === 'number' ? value + ' ' + unit : '—'),
        },
        data,
      }
    }),
  }
})
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    :title="unit ? unit.id + ' · 机组详情' : '机组详情'"
    size="min(100%, var(--app-drawer-width-md))"
    append-to-body
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="unit" class="workbench-stack device-drawer">
      <section
        class="device-drawer-section device-info-section"
        aria-labelledby="device-info-heading"
      >
        <header class="device-drawer-status device-trend-header">
          <h2 id="device-info-heading" class="app-panel-title">机组信息</h2>
          <div class="device-drawer-status">
            <el-tag size="small" :type="online ? 'success' : 'danger'" effect="plain">
              {{ online ? '通信正常' : '通信中断' }}
            </el-tag>
            <el-tag size="small" type="info" effect="plain">
              {{
                online
                  ? restarting
                    ? '重启中'
                    : unit.monitor.running
                      ? '运行中'
                      : '已停机'
                  : '状态未知'
              }}
            </el-tag>
            <el-tag
              v-if="unitReading?.event"
              size="small"
              :type="unitReading.event.level === 'error' ? 'danger' : 'warning'"
              effect="plain"
              >{{ unitReading.event.message }}{{ online ? '' : '（末次）' }}</el-tag
            >
            <span v-else class="app-caption">{{
              online ? '无未恢复故障及未确认告警' : '故障状态未知'
            }}</span>
          </div>
        </header>
        <dl class="device-info-grid">
          <div v-for="reading in summaryReadings" :key="reading.label">
            <dt>{{ reading.label }}</dt>
            <dd>
              {{ reading.value }} <small v-if="reading.unit">{{ reading.unit }}</small>
            </dd>
          </div>
        </dl>
        <div class="device-event-history" :key="unit.id">
          <DeviceEventHistory
            :farm="farm"
            :device="unit.id"
            :busy="busy || !!readOnly"
            @ack="
              (row) =>
                emit('acknowledge', {
                  id: row.id,
                  device: row.device_id,
                  at: Date.parse(row.occurred_at),
                  message: row.message,
                  version: row.version,
                  level: 'warning',
                  acknowledgedAt: null,
                })
            "
          />
          <details v-for="group in eventGroups" :key="group.key" class="device-info-alarms">
            <summary>{{ group.label }}（{{ recentEvents[group.key].length }}）</summary>
            <ul v-if="recentEvents[group.key].length">
              <li v-for="event in recentEvents[group.key]" :key="event.id + ':' + event.at">
                <el-tag
                  size="small"
                  effect="plain"
                  :type="event.level === 'error' ? 'danger' : 'warning'"
                >
                  {{
                    event.level === 'error'
                      ? event.recoveredAt == null
                        ? '未恢复'
                        : '已恢复'
                      : event.acknowledgedAt == null
                        ? '未确认'
                        : '已确认'
                  }}
                </el-tag>
                <span>{{ event.message }}</span>
                <time class="app-caption" :datetime="new Date(event.at).toISOString()">{{
                  formatTimestamp(new Date(event.at))
                }}</time>
              </li>
            </ul>
            <p v-else class="app-caption">{{ group.empty }}</p>
          </details>
        </div>
      </section>
      <div class="device-drawer-lower">
        <section
          class="device-drawer-section device-control-section"
          aria-labelledby="device-control-heading"
        >
          <header class="device-drawer-status device-trend-header">
            <h2 id="device-control-heading" class="app-panel-title">机组控制</h2>
            <span v-if="blockedReason" class="app-caption" role="status">{{ blockedReason }}</span>
          </header>
          <div v-if="pendingCommand || result" class="app-caption" role="status">
            <el-button
              v-if="pendingCommand"
              :loading="busy"
              link
              type="primary"
              @click="emit('reconcile')"
              >核对原指令</el-button
            >
            <span v-if="result"
              >协议结果 {{ result.protocol_state }} · 独立反馈
              {{ result.feedback_state === 'UNKNOWN' ? '未知' : result.feedback_state }}</span
            >
          </div>
          <div class="device-control-fields">
            <div class="device-command">
              <label class="app-caption" for="device-drawer-mode">控制模式</label>
              <el-select
                size="small"
                id="device-drawer-mode"
                :model-value="undefined"
                placeholder="选择目标模式"
                aria-label="机组控制模式"
                :disabled="!permissions?.mode || !canSwitchMode"
                @update:model-value="setMode"
              >
                <el-option
                  v-for="item in deviceControlModes"
                  :key="item.id"
                  :value="item.id"
                  :disabled="item.id === mode"
                  :label="item.label"
                />
              </el-select>
            </div>
            <div class="device-command">
              <span class="app-caption">启停与重启</span>
              <div class="device-command-row">
                <el-button
                  size="small"
                  type="primary"
                  plain
                  :disabled="!permissions?.start || !canOperate || unit.monitor.running"
                  @click="setRunning(true)"
                  >启动</el-button
                >
                <el-button
                  size="small"
                  type="danger"
                  plain
                  :disabled="!permissions?.stop || !canOperate || !unit.monitor.running"
                  @click="setRunning(false)"
                  >停机</el-button
                >
                <el-button
                  size="small"
                  :disabled="!permissions?.restart || !canOperate || !unit.monitor.running"
                  @click="restart"
                  >重启</el-button
                >
              </div>
            </div>
            <div class="device-command">
              <label class="app-caption" for="device-drawer-limit">限功率（kW）</label>
              <div class="device-command-row">
                <el-input-number
                  size="small"
                  id="device-drawer-limit"
                  aria-label="机组限功率（kW）"
                  v-model="limit"
                  placeholder="输入目标值"
                  :controls="false"
                  v-bind="energyUnitTargetLimits.P"
                  :disabled="!permissions?.limit || !canOperate"
                />
                <el-button
                  size="small"
                  :disabled="
                    !permissions?.limit || !canOperate || !inRange(limit, energyUnitTargetLimits.P)
                  "
                  aria-label="设置限功率"
                  @click="setLimit(limit)"
                  >设定</el-button
                >
                <el-button
                  size="small"
                  :disabled="!permissions?.release || !canOperate || unit.monitor.limitKw === null"
                  aria-label="解除限功率"
                  @click="setLimit(null)"
                  >解除</el-button
                >
              </div>
            </div>
            <div v-for="axis in axes" :key="axis.key" class="device-command">
              <label class="app-caption" :for="'device-drawer-' + axis.key"
                >{{ axis.label }}（°）</label
              >
              <div class="device-command-row">
                <el-input-number
                  size="small"
                  :id="'device-drawer-' + axis.key"
                  :aria-label="'机组' + axis.label + '（°）'"
                  v-model="angles[axis.key]"
                  placeholder="输入目标值"
                  :controls="false"
                  v-bind="deviceAngleLimits[axis.key]"
                  :disabled="!permissions?.[axis.key] || !canSetAngle"
                />
                <el-button
                  size="small"
                  :aria-label="'设定' + axis.label"
                  :disabled="
                    !permissions?.[axis.key] ||
                    !canSetAngle ||
                    !inRange(angles[axis.key], deviceAngleLimits[axis.key])
                  "
                  @click="setAngle(axis.key)"
                  >设定</el-button
                >
              </div>
            </div>
            <p class="device-angle-rule">桨距和偏航仅在中央监控、停机时可设定。</p>
          </div>
        </section>
        <section class="device-drawer-section" aria-labelledby="device-trend-heading">
          <header class="device-drawer-status device-trend-header">
            <h2 id="device-trend-heading" class="app-panel-title">实时趋势</h2>
            <el-select
              size="small"
              v-model="selected"
              multiple
              collapse-tags
              collapse-tags-tooltip
              aria-label="机组趋势变量"
              class="device-trend-select"
            >
              <el-option
                v-for="metric in metrics"
                :key="metric.key"
                :value="metric.key"
                :label="metric.label"
              />
            </el-select>
          </header>
          <el-empty
            v-if="!online || !frames.length || !selected.length"
            :description="
              !online
                ? '通信中断，暂无有效实时数据'
                : !selected.length
                  ? '请选择观测变量'
                  : '等待实时数据'
            "
          />
          <WorkbenchChart
            v-else
            :option="option"
            :style="{ '--trend-lanes-height': chartHeight + 'px' }"
            :label="unit.id + ' 实时趋势 · 共享时间轴'"
            :last-sample="frames[frames.length - 1]?.at"
            :structure-key="unit.id + ':' + selected.join(',')"
            merge-live
            class="device-trend-chart"
          />
        </section>
      </div>
    </div>
  </el-drawer>
</template>

<style scoped>
.device-drawer-status,
.device-command-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--app-space-2);
}
.device-drawer-section.device-info-section {
  border-block-start: 0;
  padding-block-start: 0;
}
.device-info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 6rem), 1fr));
  gap: var(--app-space-2) var(--app-space-3);
  margin: 0;
  padding: var(--app-space-3);
  border-radius: var(--app-control-radius);
  background: var(--app-bg-subtle);
}
.device-info-grid dt,
.device-info-grid small {
  color: var(--app-text-secondary);
  font-size: var(--app-font-caption);
}
.device-info-grid dd {
  margin: 0;
  color: var(--app-text-primary);
  font-variant-numeric: tabular-nums;
  font-size: var(--app-font-body);
  font-weight: var(--app-font-weight-semibold);
}
.device-event-history {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--app-space-3);
}
.device-info-alarms {
  color: var(--app-text-regular);
  font-size: var(--app-font-body);
}
.device-info-alarms summary {
  width: fit-content;
  cursor: pointer;
}
.device-info-alarms ul {
  max-block-size: 11rem;
  overflow: auto;
  margin: var(--app-space-1) 0 0;
  padding: 0;
  list-style: none;
}
.device-info-alarms li {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-1) var(--app-space-2);
  padding-block: var(--app-space-1);
}
.device-drawer {
  container-type: inline-size;
}
.device-drawer-lower {
  display: grid;
  align-items: start;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--app-space-3);
}
.device-control-fields {
  display: grid;
  gap: var(--app-space-2);
  align-content: start;
  padding: var(--app-space-3);
  border: var(--app-line-thin) var(--app-border-soft);
  border-radius: var(--app-control-radius);
  background: var(--app-bg-subtle);
}
.device-command {
  display: grid;
  gap: var(--app-space-1);
  min-width: 0;
}
.device-command-row .el-button {
  margin-inline-start: 0;
}
.device-command-row .el-input-number {
  flex: 1 1 4rem;
  width: var(--app-control-width-short);
  min-width: 0;
}
.device-control-fields .device-angle-rule {
  margin: 0;
  color: var(--app-text-secondary);
  font-size: var(--app-font-caption);
}
@container (min-width: 41rem) {
  .device-drawer-lower {
    grid-template-columns: minmax(0, 1fr) minmax(0, 2fr);
  }
  .device-drawer-lower > :last-child {
    border-inline-start: var(--app-line-thin) var(--app-border-soft);
    padding-inline-start: var(--app-space-3);
  }
}
.device-trend-select {
  width: var(--app-field-width-lg);
  max-width: 100%;
}
.device-trend-chart {
  min-width: 0;
  height: var(--trend-lanes-height);
}
.device-drawer-section {
  display: grid;
  gap: var(--app-space-2);
  border-block-start: var(--app-line-thin) var(--app-border-soft);
  padding-block-start: var(--app-space-3);
  min-width: 0;
}
.device-drawer-section h2 {
  margin: 0;
}
.device-trend-header {
  justify-content: space-between;
}
</style>
