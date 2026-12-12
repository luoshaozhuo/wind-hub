<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessageBox } from 'element-plus'
import type { EChartsOption } from 'echarts'
import { useEnergyWorkbench } from '../composables/useWorkbench'
import { WORKBENCH_MOCK } from '../api/workbench'
import { energyModes, energyTargetLimits } from '../domain/workbench'
import type { EnergyChannel, EnergyMode, EnergyOperation } from '../domain/workbench'
import { formatTimestamp } from '../utils/format'
import { workbenchTimeSeries } from '../utils/chartTheme'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchConnection from '../components/workbench/WorkbenchConnection.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'
import EnergyFarmOverview from '../components/workbench/EnergyFarmOverview.vue'
import EnergyTurbineObservation from '../components/workbench/EnergyTurbineObservation.vue'

const props = defineProps<{
  section: 'debug' | 'control' | 'results'
  farm: string
  seeded: boolean
}>()
const { data, error, loading, operate } = useEnergyWorkbench(props.farm, props.seeded)
const target = ref<number>()
const targetChannel = ref<EnergyChannel>('P')
const hours = ref<1 | 24 | 168>(1)
const trendEnd = ref(Date.now())
const manual = computed(() => data.value?.mode === 'manual')
const targetUnit = computed(() => (targetChannel.value === 'P' ? 'kW' : 'kvar'))
const targetLimit = computed(() => energyTargetLimits[targetChannel.value])
const feedback = computed(() => data.value?.feedback)
const feedbackUnit = computed(() => (feedback.value?.channel === 'P' ? 'kW' : 'kvar'))
const feedbackLabel = { applied: '模拟已到达', limited: '受可用容量限制', blocked: '未执行' }
const feedbackTone = { applied: 'success', limited: 'warning', blocked: 'danger' } as const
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
watch(
  () => data.value?.feedback?.at,
  (at) => {
    if (at) trendEnd.value = at
  },
)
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
  operate(operation)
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
        <EnergyFarmOverview
          v-model:hours="hours"
          :end="trendEnd"
          :devices="data.devices"
          :measured-kw="data.measuredKw"
          :measured-kvar="data.measuredKvar"
          :met-mast="data.metMast"
        />
        <div class="farm-control-grid">
          <WorkbenchPanel compact title="风场控制">
            <template #actions>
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
            </template>
            <el-form label-position="top" class="farm-control-form" @submit.prevent="submitTarget">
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
          </WorkbenchPanel>
          <WorkbenchPanel compact title="最近调控反馈" class="energy-feedback">
            <template #actions>
              <el-tag
                v-if="feedback"
                size="small"
                :type="feedbackTone[feedback.status]"
                effect="plain"
              >
                {{ feedbackLabel[feedback.status] }}
              </el-tag>
            </template>
            <div v-if="feedback" class="workbench-stack admin-compact-stack" role="status">
              <dl class="energy-feedback-values">
                <div>
                  <dt>目标 · {{ feedback.channel }}</dt>
                  <dd>{{ feedback.target }} {{ feedbackUnit }}</dd>
                </div>
                <div>
                  <dt>模拟并网实测</dt>
                  <dd>{{ feedback.actual }} {{ feedbackUnit }}</dd>
                </div>
              </dl>
              <p class="app-caption">
                {{
                  feedback.status === 'blocked'
                    ? '没有已授权且可控的机组'
                    : '参与机组 ' + feedback.units + ' 台'
                }}
                · {{ formatTimestamp(new Date(feedback.at)) }}
              </p>
            </div>
            <p v-else class="app-caption">尚无手动调控结果</p>
          </WorkbenchPanel>
        </div>
        <EnergyTurbineObservation :devices="data.devices" :hours="hours" :end="trendEnd" />
      </template>
      <WorkbenchPanel
        v-else-if="onDevice"
        compact
        title="单机控制授权"
        description="按设备分别授权 P / Q 通道。EnergyManager 的目标接口不接收单机设定值。"
      >
        <el-form label-position="top" class="device-control-select" @submit.prevent>
          <el-form-item label="控制设备">
            <el-select v-model="device" aria-label="控制设备" :disabled="authorizing || loading">
              <el-option
                v-for="item in data.devices"
                :key="item.id"
                :value="item.id"
                :label="item.id"
              />
            </el-select>
          </el-form-item>
        </el-form>
        <el-descriptions v-if="deviceStatus" :column="1" border size="small">
          <el-descriptions-item label="有功实测">{{
            deviceStatus.communicating ? deviceStatus.measuredKw + ' kW' : '—'
          }}</el-descriptions-item>
          <el-descriptions-item label="测量质量">{{ deviceStatus.quality }}</el-descriptions-item>
          <el-descriptions-item
            v-for="ch in ['P', 'Q'] as const"
            :key="ch"
            :label="ch === 'P' ? 'P · 有功' : 'Q · 无功'"
          >
            <div class="workbench-actions">
              <el-tag
                size="small"
                effect="plain"
                :type="data.enabled && deviceStatus.authorized[ch] ? 'success' : 'info'"
              >
                {{
                  !deviceStatus.authorized[ch]
                    ? '未授权'
                    : data.enabled
                      ? '已授权'
                      : '已授权 · 全场停用'
                }}
              </el-tag>
              <el-button
                size="small"
                :disabled="
                  busy ||
                  (!deviceStatus.authorized[ch] &&
                    (!data.enabled || !deviceStatus.ready || !deviceStatus.communicating))
                "
                :aria-label="(deviceStatus.authorized[ch] ? '撤销' : '启用') + ' ' + ch + ' 授权'"
                @click="
                  submit(
                    {
                      action: 'set-device-enabled',
                      device,
                      channel: ch,
                      enabled: !deviceStatus.authorized[ch],
                    },
                    (deviceStatus.authorized[ch] ? '撤销' : '启用') +
                      device +
                      ' 的 ' +
                      ch +
                      ' 通道授权',
                  )
                "
              >
                {{ deviceStatus.authorized[ch] ? '撤销授权' : '启用授权' }}
              </el-button>
            </div>
          </el-descriptions-item>
        </el-descriptions>
        <p v-if="!data.enabled" class="app-caption">全场控制未启用，不能开启单机授权。</p>
      </WorkbenchPanel>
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
  align-items: stretch;
}
@container (min-width: 43rem) {
  .farm-control-grid {
    grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
  }
}
.farm-control-form {
  display: flex;
  flex-wrap: wrap;
  gap: var(--app-space-2) var(--app-space-3);
  align-items: flex-end;
}
.farm-control-form .el-form-item {
  flex: 1 1 var(--app-field-width-sm);
  margin: 0;
}
.farm-control-form .el-select,
.farm-control-form .el-input-number {
  width: 100%;
}
.energy-feedback-values {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--app-space-3);
  margin: 0;
}
.energy-feedback-values dt {
  color: var(--app-text-secondary);
  font-size: var(--app-font-label);
}
.energy-feedback-values dd {
  margin: var(--app-space-1) 0 0;
  color: var(--app-text-primary);
  font-size: var(--app-font-panel-title);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.device-control-select {
  width: min(100%, var(--app-field-width-lg));
}
</style>
