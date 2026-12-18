<script setup lang="ts">
import ControlTiming from '../components/workbench/ControlTiming.vue'
import TrialPanel from '../components/workbench/TrialPanel.vue'
import { useTaskTab } from '../composables/useTaskTab'
import { computed, shallowRef, onScopeDispose, ref, watch } from 'vue'
import { confirmChange } from '../composables/useEditGuard'
import { formatTimestamp } from '../utils/format'
import type { EChartsOption } from 'echarts'
import { useEnergyWorkbench } from '../composables/useWorkbench'
import { energyStrategies, energyTargetLimits } from '../domain/workbench'
import type { EnergyChannel, EnergyOperation } from '../domain/workbench'
import { formatMeasurement } from '../utils/format'
import { workbenchTimeSeries, workbenchTrendLegend } from '../utils/chartTheme'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'
import EnergyFarmOverview from '../components/workbench/EnergyFarmOverview.vue'
import EnergyFarmSummary from '../components/workbench/EnergyFarmSummary.vue'
import EnergyTrendControls from '../components/workbench/EnergyTrendControls.vue'

import EnergyResponseMetrics from '../components/workbench/EnergyResponseMetrics.vue'
import EnergySingleControl from '../components/workbench/EnergySingleControl.vue'
import { useEnergyRecording } from '../composables/useEnergyRecording'
import { energyPlotFrames } from '../domain/energyTelemetry'
import type { EnergyCursor, EnergyFrame, EnergyMinutes } from '../domain/energyTelemetry'
import EnergyTurbineObservation from '../components/workbench/EnergyTurbineObservation.vue'

import TurbineObservationToolbar from '../components/workbench/TurbineObservationToolbar.vue'
import type { TrendAxisMode } from '../domain/trendAxisPolicy'
import EnergyVariableSelect from '../components/workbench/EnergyVariableSelect.vue'
import { useTrendPreference } from '../composables/useTrendPreference'
import { energyUnitSignalKeys } from '../domain/energyUnitSignals'

const props = defineProps<{
  section: 'debug' | 'control' | 'results'
  farm: string
}>()
const { data, error, loading, operate } = useEnergyWorkbench(props.farm)
const target = ref<number>()
const targetChannel = ref<EnergyChannel>('P')
const minutes = ref<EnergyMinutes>(10)
const manual = computed(() => data.value?.automatic === false)
const targetUnit = computed(() => (targetChannel.value === 'P' ? 'kW' : 'kvar'))
const targetLimit = computed(() => energyTargetLimits[targetChannel.value])
const busy = computed(() => authorizing.value || loading.value)
const liveSample = computed<EnergyFrame>(
  () => data.value?.frames[data.value.frames.length - 1] ?? { at: 0, farm: [], units: {} },
)
const liveNow = computed(() => liveSample.value.at)
const liveDevices = computed(() =>
  (data.value?.devices ?? []).map((unit) => {
    const [p, q, wind] = liveSample.value.units[unit.id] ?? []
    return { ...unit, measuredKw: p ?? NaN, measuredKvar: q ?? NaN, nacelleWindSpeed: wind ?? NaN }
  }),
)
const canTarget = computed(
  () =>
    !!data.value?.controlDevices.length &&
    manual.value &&
    !busy.value &&
    target.value !== undefined &&
    Number.isFinite(target.value) &&
    target.value >= targetLimit.value.min &&
    target.value <= targetLimit.value.max,
)
const debugTab = useTaskTab('energy/EnergyDebug')
const scope = useTaskTab('energy/EnergyControl')
const device = ref('')
const deviceStatus = computed(() => data.value?.devices.find(({ id }) => id === device.value))
const authorizing = ref(false)
const onDevice = computed(() => props.section === 'control' && scope.value === 'device')
watch(
  () => data.value?.devices,
  (items) => {
    if (!items?.some(({ id }) => id === device.value)) device.value = items?.[0]?.id ?? ''
  },
  { immediate: true },
)
watch([targetChannel, scope, () => props.section, manual], () => {
  target.value = undefined
})
let alive = true
onScopeDispose(() => {
  alive = false
})
const farmActive = computed(() => props.section === 'control' && !onDevice.value && !!data.value)
const singleActive = computed(() => onDevice.value && !!deviceStatus.value?.communicating)
const source = () => data.value?.source ?? ''
const farmRecorder = useEnergyRecording(
  props.farm,
  () => (error.value ? undefined : liveSample.value),
  farmActive,
  'farm',
  source,
)
const singleRecorder = useEnergyRecording(
  props.farm,
  () => {
    const selected = liveSample.value.units[device.value]
    return !error.value && selected
      ? { at: liveNow.value, farm: [], units: { [device.value]: selected } }
      : undefined
  },
  singleActive,
  'single',
  source,
)
const recorder = computed(() => (onDevice.value ? singleRecorder : farmRecorder))
const takeView = computed(() => recorder.value.recording.value || recorder.value.reviewing.value)
const frozen = shallowRef<typeof data.value>()
watch(
  [recorder, () => recorder.value.paused.value],
  ([, paused]) => {
    frozen.value = paused ? data.value : undefined
  },
  { flush: 'sync' },
)
const observed = computed(() => frozen.value ?? data.value)
const frames = computed(() => {
  if (takeView.value) return energyPlotFrames(recorder.value.frames.value)
  const window = observed.value?.frames ?? []
  const end = window[window.length - 1]?.at ?? 0
  return window.filter((frame) => frame.at >= end - minutes.value * 60000)
})
const sampleTimeFormat = new Intl.DateTimeFormat('zh-CN', { timeStyle: 'medium', hourCycle: 'h23' })
const liveTrendHint = computed(() => {
  if (recorder.value.paused.value || takeView.value || !frames.value.length) return undefined
  const at = frames.value[frames.value.length - 1]?.at
  return at === undefined ? undefined : '采样中 · 最新样本 ' + sampleTimeFormat.format(at)
})
const singleFeedback = computed(() =>
  singleRecorder.reviewing.value
    ? undefined
    : observed.value?.unitResponses[device.value]?.feedback,
)
const selectedSample = computed(() => liveSample.value.units[device.value] ?? [])
const isFiniteNumber = (value: number | null | undefined): value is number =>
  typeof value === 'number' && Number.isFinite(value)
const display = (value: number | null | undefined, unit: string, width = 0) =>
  formatMeasurement(value, width) + (isFiniteNumber(value) ? ' ' + unit : '')
const activeAlarms = computed(
  () => deviceStatus.value?.monitor.alarms.filter(({ level }) => level !== 'info') ?? [],
)
const singleAxisMode = ref<TrendAxisMode>('adaptive')
const singleSignals = useTrendPreference(
  () => JSON.stringify([props.farm, 'energy-single-variables', device.value]),
  energyUnitSignalKeys,
)
const unitOnly = computed(() => (deviceStatus.value ? [deviceStatus.value] : []))
watch(
  [onDevice, singleRecorder.reviewing, singleRecorder.frames],
  ([isSingle, reviewing, items]) => {
    if (isSingle && reviewing && items[0]) {
      const id = Object.keys(items[0].units)[0]
      if (data.value?.devices.some((item) => item.id === id) && id) device.value = id
    }
  },
)
const cursor = ref<EnergyCursor>()
watch([minutes, takeView, onDevice, device], () => {
  cursor.value = undefined
})
function moveCursor(id: string, at?: number) {
  if (at !== undefined && (cursor.value?.id !== id || cursor.value.at !== at)) {
    const index = frames.value.findIndex((frame) => frame.at === at)
    if (index >= 0) cursor.value = { id, at, index }
  } else if (at === undefined && cursor.value?.id === id) cursor.value = undefined
}
watch(frames, () => {
  if (!cursor.value) return
  const index = frames.value.findIndex(({ at }) => at === cursor.value?.at)
  cursor.value = index < 0 ? undefined : { ...cursor.value, index }
})
const copy = computed(
  () =>
    ({
      debug: {
        title: '运行调试',
        description: '从风场观测下钻到设备分配与反馈，区分目标、实测和数据质量。',
      },
      control: { title: '控制台' },
      results: {
        title: '效果分析',
        description: '对比有功目标与实测值。',
      },
    })[props.section],
)
const chart = computed<EChartsOption>(() => {
  const history = data.value?.history ?? []
  const base = workbenchTimeSeries('kW')
  return {
    ...base,
    legend: workbenchTrendLegend(base.textStyle),
    series: [
      {
        name: '有功目标',
        lineStyle: { type: 'dashed' },
        type: 'line',
        showSymbol: false,
        data: history.map((item) => [item.time, item.targetKw]),
      },
      {
        name: '实测有功',
        type: 'line',
        showSymbol: false,
        data: history.map((item) => [item.time, item.measuredKw]),
      },
    ],
  }
})
async function submit(operation: EnergyOperation, label: string, done?: () => void) {
  if (busy.value || !data.value || props.section !== 'control') return
  const unit =
    'device' in operation
      ? data.value.devices.find((item) => item.id === operation.device)
      : undefined
  if ('device' in operation && (!unit?.communicating || unit.id !== device.value)) return
  const context = () =>
    JSON.stringify([
      props.farm,
      props.section,
      scope.value,
      device.value,
      targetChannel.value,
      target.value,
      data.value?.automatic,
      data.value?.enabled,
      data.value?.controlDevices,
      data.value?.strategies,
      data.value?.targetKw,
      data.value?.targetKvar,
      unit ? deviceStatus.value : undefined,
    ])
  const initial = context()
  const readings = unit ?? data.value
  const range =
    operation.action === 'set-control-devices'
      ? '，涉及 ' + operation.devices.length + ' 台设备：' + operation.devices.join('、')
      : ''
  authorizing.value = true
  try {
    if (
      !(await confirmChange(
        '确认' + label,
        props.farm +
          ' · ' +
          (unit?.id || '全场') +
          ' · ' +
          formatTimestamp(new Date(liveNow.value)) +
          '，反馈 ' +
          formatMeasurement(readings.measuredKw, 7) +
          ' kW / ' +
          formatMeasurement(readings.measuredKvar, 7) +
          ' kvar' +
          range +
          '。请核对操作范围及当前控制方式。',
        '确认执行',
      ))
    )
      return
  } finally {
    authorizing.value = false
  }
  if (!alive || loading.value || initial !== context()) return
  operate(operation, {
    onSuccess: () => {
      done?.()
    },
  })
}
function changeAutomatic(enabled: unknown) {
  if (typeof enabled !== 'boolean' || enabled === data.value?.automatic) return
  void submit(
    { action: 'set-automatic', enabled },
    enabled ? '投入全场自动控制' : '退出全场自动控制',
  )
}
function saveDevices(devices: string[], done: () => void) {
  void submit({ action: 'set-control-devices', devices }, '保存控制机组', done)
}
function submitTarget() {
  const value = target.value
  if (!canTarget.value || value === undefined) return
  void submit(
    { action: 'set-target', channel: targetChannel.value, target: value },
    '提交手动' +
      (targetChannel.value === 'P' ? '有功' : '无功') +
      '目标 ' +
      value +
      ' ' +
      targetUnit.value,
  )
}
</script>

<template>
  <div class="workbench-stack admin-compact-stack energy-workbench">
    <WorkbenchHeader compact v-bind="copy" />
    <template v-if="section === 'debug' && farm"
      ><el-tabs v-model="debugTab"
        ><el-tab-pane label="试验管理" name="trials" /><el-tab-pane
          label="控制时序"
          name="timing" /><el-tab-pane label="试验记录" name="records" /></el-tabs
      ><ControlTiming
        v-if="debugTab === 'timing'"
        :farm="farm"
        :devices="data?.devices.map((u) => u.id) ?? []" /><TrialPanel
        v-else
        :key="farm"
        :farm="farm"
        :records="debugTab === 'records'"
    /></template>
    <el-tabs v-if="section === 'control'" v-model="scope" aria-label="控制范围">
      <el-tab-pane label="全场控制" name="farm" />
      <el-tab-pane label="单机控制" name="device" />
    </el-tabs>

    <el-alert v-if="error" :title="error.message" type="error" :closable="false" show-icon />
    <el-empty v-if="!farm" description="请先在基本配置中选择风场" />
    <el-skeleton v-else-if="!data && !error" animated />
    <template v-else-if="data">
      <div v-if="section !== 'control'" class="workbench-grid admin-compact-stack">
        <el-card shadow="never">
          <el-statistic
            v-if="data.targetKw !== null"
            title="风场有功目标"
            :value="data.targetKw"
            suffix="kW"
          />
          <div v-else>
            <span class="app-caption">风场有功目标</span>
            <p>暂无</p>
          </div>
        </el-card>
        <el-card shadow="never"
          ><el-statistic
            title="风场实测有功"
            :value="liveSample.farm[0] ?? data.measuredKw"
            suffix="kW"
        /></el-card>
        <el-card shadow="never"
          ><el-statistic
            v-if="section !== 'results'"
            title="电网频率"
            :precision="2"
            :value="data.frequencyHz"
            suffix="Hz"
          /><el-statistic
            v-else-if="data.targetKw !== null"
            title="有功跟踪偏差"
            :value="Math.abs(data.targetKw - (liveSample.farm[0] ?? data.measuredKw))"
            suffix="kW"
          />
          <div v-else>
            <span class="app-caption">有功跟踪偏差</span>
            <p>暂无</p>
          </div>
        </el-card>
      </div>
      <template v-if="section === 'control' && !onDevice">
        <EnergyFarmSummary
          :devices="liveDevices"
          :measured-kw="liveSample.farm[0] ?? null"
          :control-devices="data.controlDevices"
          :locked="data.automatic"
          :busy="busy"
          @save="saveDevices"
          :met-mast="data.metMast"
        />
        <WorkbenchPanel compact title="风场控制与趋势">
          <div class="farm-control-grid">
            <section class="farm-control-side" aria-label="风场控制">
              <div class="farm-switches" aria-label="全场控制开关">
                <label class="farm-switch-row">
                  <strong>服务使能</strong>
                  <el-switch
                    :model-value="data.enabled"
                    aria-label="能量管理服务使能"
                    :disabled="busy || !data.writable"
                    @change="
                      submit(
                        { action: 'set-enabled', enabled: $event === true },
                        $event ? '启用能量管理' : '停用能量管理并退出主动试验',
                      )
                    "
                  />
                </label>
                <label class="farm-switch-row">
                  <strong title="仅控制策略投入；退出后才能手工设定">投入</strong>
                  <el-switch
                    :model-value="data.automatic"
                    aria-label="全场自动投入"
                    :disabled="busy || !data.controlDevices.length"
                    @change="changeAutomatic"
                  />
                </label>
                <label
                  v-for="strategy in energyStrategies"
                  :key="strategy.id"
                  class="farm-switch-row"
                >
                  <span>{{ strategy.label }}</span>
                  <el-switch
                    size="small"
                    :aria-label="'开启' + strategy.label"
                    :model-value="data.strategies[strategy.id]"
                    :disabled="busy"
                    @change="
                      submit(
                        { action: 'set-strategy', strategy: strategy.id, enabled: $event === true },
                        ($event ? '开启' : '关闭') + strategy.label,
                      )
                    "
                  />
                </label>
              </div>
              <el-form
                label-position="top"
                class="farm-control-form"
                @submit.prevent="submitTarget"
                aria-label="全场手工设定"
              >
                <el-form-item label="手动通道">
                  <el-select
                    v-model="targetChannel"
                    aria-label="手动通道"
                    :disabled="!manual || busy"
                  >
                    <el-option label="有功 · P" value="P" />
                    <el-option label="无功 · Q" value="Q" />
                  </el-select>
                </el-form-item>
                <el-form-item :label="'目标值（' + targetUnit + '）'">
                  <el-input-number
                    v-model="target"
                    :min="targetLimit.min"
                    :max="targetLimit.max"
                    :controls="false"
                    :aria-label="'手动目标值（' + targetUnit + '）'"
                    :disabled="!manual || busy || !data.controlDevices.length"
                  />
                </el-form-item>
                <el-button type="primary" native-type="submit" :disabled="!canTarget"
                  >提交目标</el-button
                >
              </el-form>
            </section>
            <section class="farm-trend-side" aria-label="全场并网趋势">
              <EnergyTrendControls
                v-model:minutes="minutes"
                :controls="farmRecorder"
                :status-hint="liveTrendHint"
              />
              <EnergyFarmOverview
                :minutes="minutes"
                :frames="frames"
                :take="takeView"
                :preference-scope="JSON.stringify([farm, 'energy-farm'])"
                :cursor="cursor"
                @time-cursor="moveCursor('farm', $event)"
              />
              <EnergyResponseMetrics
                :feedback="
                  farmRecorder.reviewing.value ? undefined : (observed?.feedback ?? undefined)
                "
                :reviewing="farmRecorder.reviewing.value"
                :stats="observed?.response"
              />
            </section>
          </div>
        </WorkbenchPanel>
        <EnergyTurbineObservation
          :preference-scope="JSON.stringify([farm, 'energy-observation'])"
          :devices="data.devices"
          :frames="frames"
          :scale-frames="takeView ? recorder.frames.value : undefined"
          :cursor="cursor"
          @time-cursor="moveCursor"
          @clear-cursor="cursor = undefined"
        />
      </template>
      <template v-else-if="onDevice">
        <WorkbenchPanel compact title="单机控制与趋势" hide-header>
          <div class="farm-control-grid">
            <div class="farm-control-side">
              <EnergySingleControl
                v-model:device="device"
                :devices="data.devices"
                :sample="selectedSample"
                :busy="busy"
                :device-locked="takeView"
                @operation="submit"
              >
                <template #summary>
                  <dl class="single-summary" aria-label="单机当前状态">
                    <div>
                      <dt class="app-caption">机组型号</dt>
                      <dd>{{ deviceStatus?.model || '—' }}</dd>
                    </div>
                    <div>
                      <dt class="app-caption">额定功率</dt>
                      <dd>{{ display(deviceStatus?.ratedKw, 'kW', 7) }}</dd>
                    </div>
                    <div>
                      <dt class="app-caption">机组 / 运行状态</dt>
                      <dd>
                        {{ deviceStatus?.id || '—' }} ·
                        {{
                          !deviceStatus?.communicating
                            ? '通信中断'
                            : deviceStatus.monitor.running
                              ? '运行中'
                              : '停机'
                        }}
                      </dd>
                    </div>
                    <div class="single-summary-power">
                      <dt class="app-caption">有功 / 无功</dt>
                      <dd>
                        {{ display(selectedSample[0], 'kW', 7) }} /
                        {{ display(selectedSample[1], 'kvar', 6) }}
                      </dd>
                    </div>
                    <div>
                      <dt class="app-caption">限电模式</dt>
                      <dd>
                        {{
                          !deviceStatus?.communicating
                            ? '—'
                            : deviceStatus.monitor.limitKw === null
                              ? '不限功率'
                              : '限功率 · ' + display(deviceStatus.monitor.limitKw, 'kW')
                        }}
                      </dd>
                    </div>
                    <div>
                      <dt class="app-caption">故障 / 告警</dt>
                      <dd :title="activeAlarms.map(({ message }) => message).join('；')">
                        {{
                          activeAlarms[0]?.message ?? (deviceStatus?.communicating ? '无' : '未知')
                        }}
                      </dd>
                    </div>
                    <div>
                      <dt class="app-caption">机舱实时风速</dt>
                      <dd>{{ display(selectedSample[2], 'm/s', 4) }}</dd>
                    </div>
                  </dl>
                </template>
              </EnergySingleControl>
            </div>
            <section class="farm-trend-side" aria-label="单机趋势">
              <EnergyTrendControls
                v-model:minutes="minutes"
                :controls="singleRecorder"
                :status-hint="liveTrendHint"
              />
              <EnergyResponseMetrics
                :feedback="singleFeedback"
                :reviewing="singleRecorder.reviewing.value"
                :stats="observed?.unitResponses[device]?.response"
              />
              <TurbineObservationToolbar v-model:mode="singleAxisMode" fixed-expands>
                <template #variables>
                  <EnergyVariableSelect v-model="singleSignals" label="观测变量" show-label />
                </template>
              </TurbineObservationToolbar>
              <EnergyTurbineObservation
                :preference-scope="JSON.stringify([farm, 'energy-single', device])"
                fixed
                :single-axis-mode="singleAxisMode"
                :devices="unitOnly"
                :variables="singleSignals"
                :frames="frames"
                :scale-frames="takeView ? recorder.frames.value : undefined"
                :cursor="cursor"
                @time-cursor="moveCursor"
                @clear-cursor="cursor = undefined"
              />
            </section>
          </div>
        </WorkbenchPanel>
      </template>
      <WorkbenchPanel
        v-else-if="section === 'results'"
        compact
        title="有功目标 vs. 实测"
        description="风场级示例轨迹"
      >
        <WorkbenchChart :option="chart" label="风场有功目标与实测曲线" />
      </WorkbenchPanel>
      <WorkbenchPanel
        v-else
        compact
        title="设备分配与反馈"
        description="设备级观测：核对分配目标、设备实测和信号质量。"
      >
        <el-table :data="data.devices" row-key="id" size="small" aria-label="设备分配与反馈">
          <el-table-column prop="id" label="设备" width="110" />
          <el-table-column prop="allocatedKw" label="分配目标（kW）" min-width="140" />
          <el-table-column label="反馈有功（kW）" min-width="140">
            <template #default="{ row }">{{
              row.communicating ? display(liveSample.units[row.id]?.[0], 'kW') : '—'
            }}</template>
          </el-table-column>
          <el-table-column label="质量" min-width="116"
            ><template #default="{ row }"
              ><el-tag
                size="small"
                effect="plain"
                :type="row.quality === 'GOOD' ? 'success' : 'warning'"
                >{{ row.quality }}</el-tag
              ></template
            ></el-table-column
          >
        </el-table>
      </WorkbenchPanel>
    </template>
    <el-skeleton v-else-if="loading" animated />
  </div>
</template>

<style scoped>
.energy-workbench {
  container-type: inline-size;
}
.farm-control-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--app-space-3);
}
.farm-control-side,
.farm-trend-side {
  display: grid;
  align-content: start;
  gap: var(--app-space-3);
  min-width: 0;
}
.farm-control-side {
  padding-block-end: var(--app-space-3);
  border-block-end: var(--app-line-thin) var(--app-border-soft);
}
@container (min-width: 45rem) {
  .farm-control-grid {
    grid-template-columns: minmax(0, 1fr) minmax(0, 3fr);
  }
  .farm-control-side {
    padding-inline-end: var(--app-space-3);
    padding-block-end: 0;
    border-block-end: 0;
    border-inline-end: var(--app-line-thin) var(--app-border-soft);
  }
}
.farm-control-form {
  display: grid;
  gap: var(--app-space-3);
  justify-items: stretch;
}
.farm-control-form .el-form-item {
  margin: 0;
}
.farm-control-form .el-select,
.farm-control-form .el-input-number {
  width: 100%;
}
.farm-switches {
  display: grid;
  gap: var(--app-space-1);
  padding-block-end: var(--app-space-2);
  border-block-end: var(--app-line-thin) var(--app-border-soft);
}
.farm-switch-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: var(--app-space-1);
  font-size: var(--app-font-label);
}
.single-summary {
  margin: var(--app-space-2) 0;
  padding-block: var(--app-space-2);
  border-block: var(--app-line-thin) var(--app-border-soft);
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--app-space-2) var(--app-space-3);
}
.single-summary-power {
  grid-column: 1 / -1;
}
.single-summary dd {
  margin: var(--app-space-1) 0 0;
  font-size: var(--app-font-label);
  font-weight: var(--app-font-weight-medium);
  font-variant-numeric: tabular-nums;
}
</style>
