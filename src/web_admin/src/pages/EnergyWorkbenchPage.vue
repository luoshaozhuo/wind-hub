<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessageBox } from 'element-plus'
import type { EChartsOption } from 'echarts'
import { useEnergyWorkbench } from '../composables/useWorkbench'
import type { EnergyOperation } from '../domain/workbench'
import { workbenchTimeSeries } from '../utils/chartTheme'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchConnection from '../components/workbench/WorkbenchConnection.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'

const props = defineProps<{ section: 'debug' | 'control' | 'results' }>()
const { data, error, loading, operate } = useEnergyWorkbench()
const target = ref<number>()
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
  () => data.value?.targetKw,
  (value) => {
    target.value = value
  },
  { immediate: true },
)
const copy = computed(
  () =>
    ({
      debug: {
        title: '运行调试',
        description: '从风场观测下钻到设备分配与反馈，区分目标、实测和数据质量。',
      },
      control: {
        title: '控制台',
        description:
          '全场提交 AGC 有功目标，单机独立设置有功、无功控制授权。仅 Mock，不下发现场指令。',
      },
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
function submitTarget() {
  if (target.value === undefined || !Number.isFinite(target.value)) return
  void submit(
    { action: 'set-target', mode: 'AGC', targetKw: target.value },
    `提交 AGC 有功目标 ${target.value} kW`,
  )
}
</script>

<template>
  <div class="workbench-stack admin-compact-stack">
    <WorkbenchHeader compact v-bind="copy" />
    <WorkbenchConnection feature="能量管理" />
    <el-alert v-if="error" :title="error.message" type="error" :closable="false" show-icon />
    <template v-if="data">
      <el-tabs v-if="section === 'control'" v-model="scope" aria-label="控制范围">
        <el-tab-pane label="全场控制" name="farm" />
        <el-tab-pane label="单机控制" name="device" />
      </el-tabs>
      <div v-if="!onDevice" class="workbench-grid admin-compact-stack">
        <el-card shadow="never"
          ><el-statistic title="风场有功目标" :value="data.targetKw" suffix="kW"
        /></el-card>
        <el-card shadow="never"
          ><el-statistic title="风场实测有功" :value="data.measuredKw" suffix="kW"
        /></el-card>
        <el-card shadow="never"
          ><el-statistic
            v-if="section !== 'results'"
            title="电网频率"
            :precision="2"
            :value="data.frequencyHz"
            suffix="Hz" /><el-statistic
            v-else
            title="有功跟踪偏差"
            :value="Math.abs(data.targetKw - data.measuredKw)"
            suffix="kW"
        /></el-card>
      </div>
      <WorkbenchPanel
        v-if="section === 'control' && !onDevice"
        compact
        title="风场控制"
        description="全场使能与 AGC 有功目标独立于单机授权。"
      >
        <div class="workbench-stack admin-compact-stack">
          <div class="workbench-actions">
            <el-tag size="small" effect="plain" :type="data.enabled ? 'success' : 'info'">{{
              data.enabled ? '控制已启用' : '控制未启用'
            }}</el-tag>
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
          <el-form label-position="top" class="workbench-query" @submit.prevent="submitTarget">
            <el-form-item label="控制模式"
              ><el-tag effect="plain" size="small">AGC · 有功</el-tag></el-form-item
            >
            <el-form-item label="目标值（kW）"
              ><el-input-number
                v-model="target"
                :min="0"
                :max="9000"
                :disabled="!data.enabled || loading"
            /></el-form-item>
            <div class="workbench-actions">
              <el-button
                type="primary"
                class="app-primary-action"
                native-type="submit"
                :disabled="!data.enabled || loading || authorizing || target === undefined"
                >提交有功目标</el-button
              >
            </div>
          </el-form>
          <el-descriptions :column="1" size="small" border>
            <template #title><span class="app-panel-title">最近命令结果</span></template>
            <el-descriptions-item label="执行结果">{{
              data.progress ?? '尚未提交目标'
            }}</el-descriptions-item>
            <el-descriptions-item label="操作时间">{{
              data.updatedAt ? new Date(data.updatedAt).toLocaleString() : '暂无'
            }}</el-descriptions-item>
          </el-descriptions>
        </div>
      </WorkbenchPanel>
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
          <el-descriptions-item label="有功实测"
            >{{ deviceStatus.measuredKw }} kW</el-descriptions-item
          >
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
                  loading || authorizing || (!data.enabled && !deviceStatus.authorized[ch])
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
          <el-table-column prop="measuredKw" label="反馈有功（kW）" min-width="140" />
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
.device-control-select {
  width: min(100%, var(--app-field-width-lg));
}
</style>
