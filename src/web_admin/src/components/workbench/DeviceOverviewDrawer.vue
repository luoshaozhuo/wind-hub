<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { EChartsOption } from 'echarts'
import { energyUnitModes, energyUnitTargetLimits } from '../../domain/workbench'
import type { EnergyDevice, EnergyOperation } from '../../domain/workbench'
import { deviceAngleLimits, type DeviceMonitorFrame } from '../../domain/deviceOverview'
import {
  baseAxisLabel,
  baseChartOption,
  baseSplitLine,
  verticalTrendStroke,
  waveformLine,
  waveformTrendStroke,
  workbenchTrendPalette,
  workbenchTrendLegend,
} from '../../utils/chartTheme'
import WorkbenchChart from './WorkbenchChart.vue'
import { useTrendPreference } from '../../composables/useTrendPreference'

const props = defineProps<{
  modelValue: boolean
  farm: string
  unit?: EnergyDevice
  frames: readonly DeviceMonitorFrame[]
  busy: boolean
  enabled: boolean
}>()
const emit = defineEmits<{
  'update:modelValue': [open: boolean]
  operation: [value: EnergyOperation, label: string]
}>()

const metrics = [
  { key: 'powerKw', label: '有功功率', unit: 'kW' },
  { key: 'pitchDeg', label: '桨距角', unit: '°' },
  { key: 'yawDeg', label: '偏航角', unit: '°' },
  { key: 'windSpeed', label: '风速', unit: 'm/s' },
  { key: 'reactiveKvar', label: '无功功率', unit: 'kvar' },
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
const canOperate = computed(
  () => props.enabled && !props.busy && online.value && !!props.unit?.ready,
)
const manual = computed(() => props.unit?.generationMode === 'manual')
const activeMetrics = computed(() => metrics.filter(({ key }) => selected.value.includes(key)))
const blockedReason = computed(() => {
  if (!online.value) return '通信中断，操作不可用'
  if (!props.unit?.ready) return '机组未就绪，操作不可用'
  if (!props.enabled) return '全场未启用，操作不可用'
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
function toggleAuthorization(channel: 'P' | 'Q') {
  if (props.unit)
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

const option = computed<EChartsOption>(() => {
  const base = baseChartOption()
  const palette = workbenchTrendPalette()
  const axes = activeMetrics.value
  const start = props.frames[0]?.at
  const end = props.frames[props.frames.length - 1]?.at
  const colors = palette
  const text = baseAxisLabel()
  return {
    ...base,
    legend: workbenchTrendLegend(base.textStyle),
    tooltip: { ...base.tooltip, confine: true },
    grid: {
      top: 50,
      bottom: 31,
      left: axes.length >= 3 ? 81 : 43,
      right: axes.length >= 5 ? 124 : axes.length >= 4 ? 81 : 43,
    },
    xAxis: {
      type: 'time',
      min: start,
      max: end === start && end !== undefined ? end + 1000 : end,
      splitNumber: 4,
      axisLabel: { ...text, hideOverlap: true, formatter: '{HH}:{mm}:{ss}' },
      axisPointer: { snap: true },
    },
    yAxis: axes.map(({ key, label, unit }, i) => {
      const color = colors[metrics.findIndex((metric) => metric.key === key)]!
      return {
        type: 'value',
        name: unit,
        scale: true,
        splitNumber: 4,
        position: i % 2 ? 'right' : 'left',
        offset: Math.floor(i / 2) * 41,
        axisLabel: { ...text, color, hideOverlap: true },
        axisLine: { show: true, lineStyle: { color: verticalTrendStroke(color) } },
        nameTextStyle: { ...text, color },
        splitLine: { ...baseSplitLine(), show: i === 0 },
        axisPointer: { show: false },
        nameGap: label.length ? 12 : undefined,
      }
    }),
    series: axes.map(({ key, label, unit }, i) => {
      const index = metrics.findIndex((metric) => metric.key === key)
      const data = props.frames.map((frame) => [frame.at, frame[key] ?? null])
      return {
        ...waveformLine,
        name: label,
        yAxisIndex: i,
        showSymbol: false,
        itemStyle: { color: colors[index] },
        lineStyle: {
          color: waveformTrendStroke(colors[index]!, data),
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
      <div class="device-drawer-status">
        <el-tag type="info" effect="plain">Mock 模拟</el-tag>
        <el-tag :type="online ? 'success' : 'warning'" effect="plain">
          {{ online ? '通信正常' : '通信中断' }}
        </el-tag>
        <el-tag type="info" effect="plain">{{
          online ? (unit.monitor.running ? '运行中' : '已停机') : '状态未知'
        }}</el-tag>
        <span v-if="blockedReason" class="app-caption">{{ blockedReason }}</span>
      </div>
      <section class="device-drawer-section" aria-labelledby="device-control-heading">
        <h2 id="device-control-heading" class="app-panel-title">机组控制</h2>
        <div class="device-drawer-controls">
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
                :disabled="!canOperate || unit.monitor.running"
                @click="setRunning(true)"
                >启动机组</el-button
              >
              <el-button
                size="small"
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
          <section v-for="ch in ['P', 'Q'] as const" :key="ch" class="device-command">
            <div class="device-command-row">
              <label class="app-caption" :for="'device-drawer-' + ch">{{
                ch === 'P' ? '有功目标（kW）' : '无功目标（kvar）'
              }}</label>
              <el-button
                size="small"
                link
                :disabled="!canOperate"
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
                :disabled="!canSetPower(ch) || !inRange(targets[ch], energyUnitTargetLimits[ch])"
                @click="setPower(ch)"
                >{{ ch === 'P' ? '提交有功' : '提交无功' }}</el-button
              >
            </div>
          </section>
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
          <p class="app-caption device-command-wide">
            有功/无功需机组运行、手动模式及对应通道授权；变桨和偏航仅在停机且处于手动模式时可用。
          </p>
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
.device-drawer-controls {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-md)), 1fr));
  gap: var(--app-space-2) var(--app-space-3);
}
.device-command {
  display: grid;
  align-content: start;
  gap: var(--app-space-1);
  min-width: 0;
}
.device-command-wide {
  grid-column: 1 / -1;
}
.device-command-row .el-button {
  margin-inline-start: 0;
}
.device-command-row .el-input-number {
  width: var(--app-control-width-short);
}
.device-trend-select {
  width: var(--app-field-width-lg);
  max-width: 100%;
}
.device-trend-chart {
  min-width: 0;
  height: var(--app-chart-height-lg);
}
.device-drawer-section {
  display: grid;
  gap: var(--app-space-2);
  border-block-start: 1px solid var(--app-border-soft);
  padding-block-start: var(--app-space-3);
  min-width: 0;
}
.device-drawer-section h2,
.device-command-wide {
  margin: 0;
}
.device-trend-header {
  justify-content: space-between;
}
</style>
