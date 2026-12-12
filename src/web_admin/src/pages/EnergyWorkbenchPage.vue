<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { EChartsOption } from 'echarts'
import { useEnergyWorkbench } from '../composables/useWorkbench'
import { WORKBENCH_MOCK } from '../api/workbench'
import { energyModes, energyTargetLimits } from '../domain/workbench'
import type { EnergyChannel, EnergyMode, EnergyOperation } from '../domain/workbench'
import { workbenchTimeSeries } from '../utils/chartTheme'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchConnection from '../components/workbench/WorkbenchConnection.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'
import EnergyFarmOverview from '../components/workbench/EnergyFarmOverview.vue'
import EnergyFarmSummary from '../components/workbench/EnergyFarmSummary.vue'
import EnergyTrendControls from '../components/workbench/EnergyTrendControls.vue'
import EnergyResponseMetrics from '../components/workbench/EnergyResponseMetrics.vue'
import EnergySingleControl from '../components/workbench/EnergySingleControl.vue'
import { useEnergyRecording } from '../composables/useEnergyRecording'
import { energyWindow, sampleEnergyFrame } from '../domain/energyTelemetry'
import type { EnergyCursor, EnergyFrame, EnergyMinutes } from '../domain/energyTelemetry'
import EnergyTurbineObservation from '../components/workbench/EnergyTurbineObservation.vue'

const props = defineProps<{
  section: 'debug' | 'control' | 'results'
  farm: string
  seeded: boolean
}>()
const { data, error, loading, operate } = useEnergyWorkbench(props.farm, props.seeded)
const target = ref<number>()
const targetChannel = ref<EnergyChannel>('P')
const minutes = ref<EnergyMinutes>(10)
const manual = computed(() => data.value?.mode === 'manual')
const targetUnit = computed(() => (targetChannel.value === 'P' ? 'kW' : 'kvar'))
const targetLimit = computed(() => energyTargetLimits[targetChannel.value])
const busy = computed(() => authorizing.value || loading.value)
const canTarget = computed(
  () =>
    !!data.value?.enabled &&
    manual.value &&
    !busy.value &&
    target.value !== undefined &&
    Number.isFinite(target.value) &&
    target.value >= targetLimit.value.min &&
    target.value <= targetLimit.value.max,
)
const scope = ref('farm')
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
watch(
  [targetChannel, () => data.value?.targetKw, () => data.value?.targetKvar],
  ([ch, p, q]) => {
    const previous = ch === 'P' ? p : q
    target.value = previous ?? undefined
  },
  { immediate: true },
)
const farmActive = computed(() => props.section === 'control' && !onDevice.value && !!data.value)
const singleActive = computed(() => onDevice.value && !!deviceStatus.value?.communicating)
const frameAt = (at: number): EnergyFrame =>
  data.value ? sampleEnergyFrame(data.value.telemetry, at) : { at, farm: [], units: {} }
const farmRecorder = useEnergyRecording(props.farm, frameAt, farmActive)
const singleRecorder = useEnergyRecording(
  props.farm,
  (at) => {
    const selected = frameAt(at).units[device.value]
    return { at, farm: [], units: selected ? { [device.value]: selected } : {} }
  },
  singleActive,
  'single',
)
const recorder = computed(() => (onDevice.value ? singleRecorder : farmRecorder))
const takeView = computed(() => recorder.value.recording.value || recorder.value.reviewing.value)
const trendEnd = computed(() => {
  const telemetry = data.value?.telemetry
  const latest =
    telemetry?.changes[telemetry.changes.length - 1]?.frame.at ?? telemetry?.initial.at ?? 0
  const now = recorder.value.now.value
  if (recorder.value.paused.value) return now
  return now - latest <= 25_000
    ? Math.max(latest, Math.floor(now / 1_000) * 1_000)
    : Math.max(Math.floor(now / 60_000) * 60_000, latest + 20_000)
})
const frames = computed(() =>
  takeView.value
    ? recorder.value.frames.value
    : data.value
      ? energyWindow(data.value.telemetry, trendEnd.value, minutes.value)
      : [],
)
const observedAt = computed(() =>
  takeView.value && frames.value.length
    ? frames.value[frames.value.length - 1]!.at
    : farmRecorder.now.value,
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
watch([trendEnd, () => data.value?.telemetry], () => {
  if (!takeView.value) cursor.value = undefined
})
const copy = computed(
  () =>
    ({
      debug: {
        title: '运行调试',
        description: '从风场观测下钻到设备分配与反馈，区分目标、实测和数据质量。',
      },
      control: { title: '控制台', description: '仅 Mock，不下发现场指令。' },
      results: {
        title: '效果分析',
        description: '对比最近一次演示中的有功目标与实测，不作为现场验收数据。',
      },
    })[props.section],
)
const chart = computed<EChartsOption>(() => {
  const history = data.value?.history ?? []
  return {
    ...workbenchTimeSeries('kW'),
    legend: {},
    series: [
      {
        name: '有功目标',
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
async function submit(operation: EnergyOperation, label: string) {
  if (authorizing.value || loading.value) return
  authorizing.value = true
  try {
    await ElMessageBox.confirm(`确认${label}？仅执行 Mock。`, '确认控制操作', {
      type: 'warning',
      confirmButtonText: '确认',
      cancelButtonText: '返回',
    })
  } catch {
    return
  } finally {
    authorizing.value = false
  }
  operate(operation, {
    onSuccess: (snapshot) => {
      if (operation.action === 'set-unit-target') {
        const unit = operation.channel === 'P' ? 'kW' : 'kvar'
        ElMessage.success(operation.device + ' 模拟指令已受理：' + operation.target + ' ' + unit)
      }
      if (operation.action !== 'set-target' || !snapshot.feedback) return
      const result = snapshot.feedback
      const unit = result.channel === 'P' ? 'kW' : 'kvar'
      if (result.status === 'blocked') ElMessage.warning('未执行：没有跟随全场且已授权的机组')
      else if (result.status === 'limited')
        ElMessage.warning('受可用容量限制，预测可达 ' + result.actual + ' ' + unit)
      else ElMessage.success('模拟目标已受理：' + result.target + ' ' + unit)
    },
  })
}
function switchMode(mode: EnergyMode) {
  if (mode === data.value?.mode) return
  const entry = energyModes.find(({ id }) => id === mode)
  if (entry) void submit({ action: 'set-mode', mode }, '切换到' + entry.label + '模式')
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
    <WorkbenchConnection feature="能量管理" />
    <el-alert v-if="error" :title="error.message" type="error" :closable="false" show-icon />
    <el-empty
      v-if="WORKBENCH_MOCK && !seeded"
      :description="farm ? '当前风场未接入能量管理 Mock' : '请先在系统配置中选择风场'"
    />
    <template v-else-if="data">
      <el-tabs v-if="section === 'control'" v-model="scope" aria-label="控制范围">
        <el-tab-pane label="全场控制" name="farm" />
        <el-tab-pane label="单机控制" name="device" />
      </el-tabs>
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
          ><el-statistic title="风场实测有功" :value="data.measuredKw" suffix="kW"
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
            :value="Math.abs(data.targetKw - data.measuredKw)"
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
          :devices="data.devices"
          :measured-kw="data.measuredKw"
          :met-mast="data.metMast"
        />
        <WorkbenchPanel compact title="风场控制与趋势">
          <div class="farm-control-grid">
            <section class="farm-control-side" aria-label="风场控制">
              <div class="workbench-actions">
                <el-tag size="small" effect="plain" :type="data.enabled ? 'success' : 'info'">
                  {{ data.enabled ? '控制已启用' : '控制未启用' }}
                </el-tag>
                <el-button
                  size="small"
                  :loading="loading"
                  :disabled="authorizing"
                  @click="
                    submit(
                      { action: 'set-enabled', enabled: !data.enabled },
                      data.enabled ? '停用风场控制' : '启用风场控制',
                    )
                  "
                  >{{ data.enabled ? '停用控制' : '启用控制' }}</el-button
                >
              </div>
              <el-form
                label-position="top"
                class="farm-control-form"
                @submit.prevent="submitTarget"
              >
                <el-form-item label="控制模式">
                  <el-select
                    :model-value="data.mode"
                    aria-label="全场控制模式"
                    :disabled="busy"
                    @update:model-value="switchMode"
                  >
                    <el-option
                      v-for="item in energyModes"
                      :key="item.id"
                      :value="item.id"
                      :label="item.label"
                    />
                  </el-select>
                </el-form-item>
                <template v-if="manual">
                  <el-form-item label="手动通道">
                    <el-select v-model="targetChannel" aria-label="手动通道" :disabled="busy">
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
                      :disabled="!data.enabled || busy"
                    />
                  </el-form-item>
                  <el-button type="primary" native-type="submit" :disabled="!canTarget"
                    >提交目标</el-button
                  >
                </template>
              </el-form>
            </section>
            <section class="farm-trend-side" aria-label="全场并网趋势">
              <EnergyTrendControls v-model:minutes="minutes" :controls="farmRecorder" />
              <EnergyFarmOverview
                :minutes="minutes"
                :frames="frames"
                :take="takeView"
                :cursor="cursor"
                @time-cursor="moveCursor('farm', $event)"
              />
              <EnergyResponseMetrics
                v-if="data.feedback"
                :feedback="data.feedback"
                :telemetry="data.telemetry"
                :observed-at="observedAt"
              />
            </section>
          </div>
        </WorkbenchPanel>
        <EnergyTurbineObservation
          :devices="data.devices"
          :frames="frames"
          :cursor="cursor"
          @time-cursor="moveCursor"
          @clear-cursor="cursor = undefined"
        />
      </template>
      <template v-else-if="onDevice">
        <EnergySingleControl
          v-model:device="device"
          :devices="data.devices"
          :enabled="data.enabled"
          :busy="busy"
          :device-locked="takeView"
          @operation="submit"
        />
        <EnergyTurbineObservation
          fixed
          :devices="unitOnly"
          :frames="frames"
          :cursor="cursor"
          @time-cursor="moveCursor"
          @clear-cursor="cursor = undefined"
        >
          <template #actions>
            <EnergyTrendControls v-model:minutes="minutes" :controls="singleRecorder" />
          </template>
        </EnergyTurbineObservation>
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
            <template #default="{ row }">{{ row.communicating ? row.measuredKw : '—' }}</template>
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
  border-block-end: 1px solid var(--app-border-soft);
}
@container (min-width: 45rem) {
  .farm-control-grid {
    grid-template-columns: minmax(0, 1fr) minmax(0, 3fr);
  }
  .farm-control-side {
    padding-inline-end: var(--app-space-3);
    padding-block-end: 0;
    border-block-end: 0;
    border-inline-end: 1px solid var(--app-border-soft);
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
</style>
