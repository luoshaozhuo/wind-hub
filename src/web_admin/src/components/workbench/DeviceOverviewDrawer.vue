<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { EChartsOption } from 'echarts'
import { Compass, Lightning, SwitchButton } from '@element-plus/icons-vue'
import { energyUnitModes, energyUnitTargetLimits } from '../../domain/workbench'
import type { EnergyDevice, EnergyOperation } from '../../domain/workbench'
import {
  deviceAngleLimits,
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
  authorizationEnabled: boolean
}>()
const emit = defineEmits<{
  'update:modelValue': [open: boolean]
  operation: [value: EnergyOperation, label: string]
}>()

const metrics = [
  { key: 'powerKw', label: '有功功率', unit: 'kW' },
  { key: 'pitchDeg', label: '叶片 1 桨距角', unit: '°' },
  { key: 'yawDeg', label: '偏航角', unit: '°' },
  { key: 'windSpeed', label: '风速', unit: 'm/s' },
  { key: 'reactiveKvar', label: '无功功率', unit: 'kvar' },
  { key: 'blade2Deg', label: '叶片 2 桨距角', unit: '°' },
  { key: 'blade3Deg', label: '叶片 3 桨距角', unit: '°' },
  { key: 'rotorRpm', label: '叶轮转速', unit: 'rpm' },
  { key: 'coolantC', label: '变流器冷却水温', unit: '°C' },
  { key: 'vibrationMs2', label: '机舱振动加速度', unit: 'm/s²' },
] as const
const selected = useTrendPreference(
  () => JSON.stringify([props.farm, 'device-drawer', props.unit?.id]),
  metrics.map(({ key }) => key),
  ['powerKw', 'pitchDeg', 'yawDeg', 'windSpeed'],
)
const limit = ref<number>()
const pitch = ref<number>()
const yaw = ref<number>()
const targets = ref<{ P?: number; Q?: number }>({})
const online = computed(() => props.unit?.communicating === true)
const canOperate = computed(() => !props.busy && online.value && !!props.unit?.ready)
const manual = computed(() => props.unit?.generationMode === 'manual')
const activeMetrics = computed(() => metrics.filter(({ key }) => selected.value.includes(key)))
const unitReading = computed(() => props.unit && deviceTileSnapshot(props.unit, props.liveFrame))
const latest = computed(() => props.frames[props.frames.length - 1])
const recentUnitAlarms = computed(() =>
  [...(props.unit?.monitor.alarms ?? [])].sort((a, b) => b.at - a.at).slice(0, 3),
)
const alarmLevels = { error: '故障', warning: '告警', info: '提示' } as const
const summaryReadings = computed<{ label: string; value: string; unit?: string }[]>(() => {
  const unit = props.unit
  if (!unit) return []
  const live = unitReading.value
  const current = latest.value
  const mode = energyUnitModes.find(({ id }) => id === unit.generationMode)?.label
  const reading = (label: string, value: number | null | undefined, unit: string) => ({
    label,
    value: formatMeasurement(value),
    unit: value == null ? undefined : unit,
  })
  return [
    { label: '机组型号', value: unit.model },
    { label: '分组', value: unit.group },
    reading('额定功率', unit.ratedKw, 'kW'),
    { label: '控制模式', value: online.value ? (mode ?? '—') : '—' },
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
  if (!online.value) return '通信中断，操作不可用'
  if (!props.unit?.ready) return '机组未就绪，操作不可用'
  return ''
})

watch(
  [
    () => props.unit?.id,
    () => props.unit?.monitor.limitKw,
    () => props.unit?.monitor.pitchDeg,
    () => props.unit?.monitor.yawDeg,
  ],
  ([, limitKw, pitchDeg, yawDeg], previous) => {
    if (!previous || previous[0] !== props.unit?.id) targets.value = {}
    limit.value = limitKw ?? undefined
    pitch.value = pitchDeg
    yaw.value = yawDeg
  },
  { immediate: true },
)

const inRange = (value: number | undefined, range: { min: number; max: number }): value is number =>
  value !== undefined && Number.isFinite(value) && value >= range.min && value <= range.max

function request(operation: EnergyOperation, message: string) {
  if (canOperate.value && props.unit) emit('operation', operation, props.unit.id + '：' + message)
}
function setMode(value: unknown) {
  const mode = energyUnitModes.find(({ id }) => id === value)
  if (props.unit && mode && mode.id !== props.unit.generationMode)
    request(
      { action: 'set-unit-mode', device: props.unit.id, mode: mode.id },
      '切换至' + mode.label,
    )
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
const canSetPower = (channel: 'P' | 'Q') =>
  canOperate.value &&
  manual.value &&
  !!props.unit?.monitor.running &&
  !!props.unit.authorized[channel]
const canAuthorize = (channel: 'P' | 'Q') =>
  canOperate.value &&
  (manual.value || props.authorizationEnabled || !!props.unit?.authorized[channel])
function toggleAuthorization(channel: 'P' | 'Q') {
  if (props.unit && canAuthorize(channel))
    request(
      {
        action: 'set-device-enabled',
        device: props.unit.id,
        channel,
        enabled: !props.unit.authorized[channel],
      },
      (props.unit.authorized[channel] ? '撤销 ' : '启用 ') + channel + ' 通道授权',
    )
}
function setPower(channel: 'P' | 'Q') {
  const target = targets.value[channel]
  if (props.unit && canSetPower(channel) && inRange(target, energyUnitTargetLimits[channel]))
    request(
      { action: 'set-unit-target', device: props.unit.id, channel, target },
      (channel === 'P' ? '有功 ' : '无功 ') + target + (channel === 'P' ? ' kW' : ' kvar'),
    )
}
const canSetAngle = computed(() => canOperate.value && manual.value && !props.unit?.monitor.running)
function setAngle(axis: 'pitch' | 'yaw') {
  const degrees = axis === 'pitch' ? pitch.value : yaw.value
  if (props.unit && canSetAngle.value && inRange(degrees, deviceAngleLimits[axis]))
    request(
      { action: 'set-unit-angle', device: props.unit.id, axis, degrees },
      (axis === 'pitch' ? '变桨至 ' : '偏航至 ') + degrees + '°',
    )
}

const lanePlotHeight = 58
const laneGap = 32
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
              {{ online ? (unit.monitor.running ? '运行中' : '已停机') : '状态未知' }}
            </el-tag>
            <el-tag
              v-if="unitReading?.event"
              size="small"
              :type="unitReading.event.level === 'error' ? 'danger' : 'warning'"
              effect="plain"
              >{{ unitReading.event.message }}{{ online ? '' : '（末次）' }}</el-tag
            >
            <span v-else class="app-caption">{{ online ? '无未恢复故障' : '故障状态未知' }}</span>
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
        <details v-if="recentUnitAlarms.length" class="device-info-alarms">
          <summary>{{ online ? '最近告警' : '历史告警' }}（{{ recentUnitAlarms.length }}）</summary>
          <ul>
            <li v-for="alarm in recentUnitAlarms" :key="alarm.id">
              <el-tag
                size="small"
                effect="plain"
                :type="
                  alarm.level === 'error'
                    ? 'danger'
                    : alarm.level === 'warning'
                      ? 'warning'
                      : 'info'
                "
              >
                {{ alarmLevels[alarm.level] }}
              </el-tag>
              <span>{{ alarm.message }}</span>
              <time class="app-caption" :datetime="new Date(alarm.at).toISOString()">{{
                formatTimestamp(new Date(alarm.at))
              }}</time>
            </li>
          </ul>
        </details>
      </section>
      <section class="device-drawer-section" aria-labelledby="device-control-heading">
        <div class="device-drawer-status device-trend-header">
          <h2 id="device-control-heading" class="app-panel-title">机组控制</h2>
          <span v-if="blockedReason" class="app-caption">{{ blockedReason }}</span>
        </div>
        <div class="device-control-board">
          <section
            class="device-control-group device-control-operation"
            aria-labelledby="device-operation-group"
          >
            <header class="device-control-group-head">
              <h3 id="device-operation-group">
                <el-icon aria-hidden="true"><SwitchButton /></el-icon>运行
              </h3>
            </header>
            <div class="device-control-fields">
              <section class="device-command">
                <label class="app-caption" for="device-drawer-mode">发电模式</label>
                <el-select
                  size="small"
                  id="device-drawer-mode"
                  :model-value="unit.generationMode"
                  aria-label="机组发电模式"
                  :disabled="!canOperate"
                  @update:model-value="setMode"
                >
                  <el-option
                    v-for="mode in energyUnitModes"
                    :key="mode.id"
                    :value="mode.id"
                    :label="mode.label"
                  />
                </el-select>
              </section>
              <section class="device-command">
                <span class="app-caption">启停机</span>
                <div class="device-command-row">
                  <el-button
                    size="small"
                    type="primary"
                    plain
                    :disabled="!canOperate || unit.monitor.running"
                    @click="setRunning(true)"
                    >启动机组</el-button
                  >
                  <el-button
                    size="small"
                    type="danger"
                    plain
                    :disabled="!canOperate || !unit.monitor.running"
                    @click="setRunning(false)"
                    >停止机组</el-button
                  >
                </div>
              </section>
              <section class="device-command">
                <label class="app-caption" for="device-drawer-limit">限功率（kW）</label>
                <div class="device-command-row">
                  <el-input-number
                    size="small"
                    id="device-drawer-limit"
                    aria-label="机组限功率（kW）"
                    v-model="limit"
                    :controls="false"
                    v-bind="energyUnitTargetLimits.P"
                    :disabled="!canOperate"
                    placeholder="不限"
                  />
                  <el-button
                    size="small"
                    :disabled="!canOperate || !inRange(limit, energyUnitTargetLimits.P)"
                    @click="setLimit(limit)"
                    >设置限功率</el-button
                  >
                  <el-button
                    size="small"
                    text
                    :disabled="!canOperate || unit.monitor.limitKw === null"
                    @click="setLimit(null)"
                    >解除限功率</el-button
                  >
                </div>
              </section>
            </div>
          </section>
          <div class="device-control-pair">
            <section class="device-control-group" aria-labelledby="device-power-group">
              <header class="device-control-group-head">
                <h3 id="device-power-group">
                  <el-icon aria-hidden="true"><Lightning /></el-icon>功率目标
                </h3>
                <span class="app-caption">需手动且运行</span>
              </header>
              <div class="device-control-fields">
                <section v-for="ch in ['P', 'Q'] as const" :key="ch" class="device-command">
                  <div class="device-command-caption">
                    <label class="app-caption" :for="'device-drawer-' + ch">{{
                      ch === 'P' ? '有功目标（kW）' : '无功目标（kvar）'
                    }}</label>
                    <el-button
                      size="small"
                      link
                      :type="unit.authorized[ch] ? 'success' : 'info'"
                      :disabled="!canAuthorize(ch)"
                      :aria-label="(unit.authorized[ch] ? '撤销 ' : '启用 ') + ch + ' 授权'"
                      @click="toggleAuthorization(ch)"
                      >{{ unit.authorized[ch] ? '已授权' : '未授权' }}</el-button
                    >
                  </div>
                  <div class="device-command-row">
                    <el-input-number
                      size="small"
                      :id="'device-drawer-' + ch"
                      :aria-label="ch === 'P' ? '机组有功目标（kW）' : '机组无功目标（kvar）'"
                      v-model="targets[ch]"
                      :controls="false"
                      v-bind="energyUnitTargetLimits[ch]"
                      :disabled="!canSetPower(ch)"
                    />
                    <el-button
                      size="small"
                      :disabled="
                        !canSetPower(ch) || !inRange(targets[ch], energyUnitTargetLimits[ch])
                      "
                      @click="setPower(ch)"
                      >{{ ch === 'P' ? '提交有功' : '提交无功' }}</el-button
                    >
                  </div>
                </section>
              </div>
            </section>
            <section class="device-control-group" aria-labelledby="device-attitude-group">
              <header class="device-control-group-head">
                <h3 id="device-attitude-group">
                  <el-icon aria-hidden="true"><Compass /></el-icon>姿态设定
                </h3>
                <span class="app-caption">需手动且停机</span>
              </header>
              <div class="device-control-fields">
                <section class="device-command">
                  <label class="app-caption" for="device-drawer-pitch">桨距角（°）</label>
                  <div class="device-command-row">
                    <el-input-number
                      size="small"
                      id="device-drawer-pitch"
                      aria-label="机组桨距角（°）"
                      v-model="pitch"
                      :controls="false"
                      v-bind="deviceAngleLimits.pitch"
                      :disabled="!canSetAngle"
                    />
                    <el-button
                      size="small"
                      :disabled="!canSetAngle || !inRange(pitch, deviceAngleLimits.pitch)"
                      @click="setAngle('pitch')"
                      >设定变桨</el-button
                    >
                  </div>
                </section>
                <section class="device-command">
                  <label class="app-caption" for="device-drawer-yaw">偏航角（°）</label>
                  <div class="device-command-row">
                    <el-input-number
                      size="small"
                      id="device-drawer-yaw"
                      aria-label="机组偏航角（°）"
                      v-model="yaw"
                      :controls="false"
                      v-bind="deviceAngleLimits.yaw"
                      :disabled="!canSetAngle"
                    />
                    <el-button
                      size="small"
                      :disabled="!canSetAngle || !inRange(yaw, deviceAngleLimits.yaw)"
                      @click="setAngle('yaw')"
                      >设定偏航</el-button
                    >
                  </div>
                </section>
              </div>
            </section>
          </div>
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
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 8rem), 1fr));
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
  margin: var(--app-space-1) 0 0;
  color: var(--app-text-primary);
  font-variant-numeric: tabular-nums;
  font-size: var(--app-font-body);
  font-weight: var(--app-font-weight-semibold);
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
.device-control-board {
  display: grid;
  gap: var(--app-space-2);
  container-type: inline-size;
}
.device-control-group {
  display: grid;
  align-content: start;
  min-width: 0;
  border: 1px solid var(--app-border-soft);
  border-radius: var(--app-panel-radius);
  background: var(--app-bg-surface);
}
.device-control-group-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--app-space-2);
  padding: var(--app-space-2) var(--app-space-3);
  background: var(--app-bg-subtle);
  border-block-end: 1px solid var(--app-border-soft);
  border-start-start-radius: inherit;
  border-start-end-radius: inherit;
}
.device-control-group-head h3 {
  display: inline-flex;
  align-items: center;
  gap: var(--app-space-1);
  margin: 0;
  font-size: var(--app-font-body);
  font-weight: var(--app-font-weight-semibold);
}
.device-control-group-head .el-icon {
  color: var(--app-status-info);
}
.device-control-fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 9rem), 1fr));
  gap: var(--app-space-2) var(--app-space-3);
  padding: var(--app-space-2) var(--app-space-3) var(--app-space-3);
}
.device-control-pair {
  display: grid;
  gap: var(--app-space-2);
}
.device-command {
  display: grid;
  align-content: start;
  gap: var(--app-space-1);
  min-width: 0;
}
.device-command-caption {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--app-space-1);
  min-block-size: var(--app-space-4);
}
.device-command-row .el-button {
  margin-inline-start: 0;
}
.device-command-row .el-input-number {
  flex: 1 1 4.5rem;
  width: var(--app-control-width-short);
  min-width: 0;
}
@container (min-width: 45rem) {
  .device-control-pair {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .device-control-operation .device-control-fields {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) minmax(0, 1.5fr);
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
  border-block-start: 1px solid var(--app-border-soft);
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
