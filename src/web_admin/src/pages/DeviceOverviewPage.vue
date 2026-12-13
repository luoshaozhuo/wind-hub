<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import DeviceEventSummary from '../components/workbench/DeviceEventSummary.vue'
import DeviceOverviewCards from '../components/workbench/DeviceOverviewCards.vue'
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
  summarizeEquipment,
  withDemoGridRequests,
} from '../domain/deviceOverview'

const props = defineProps<{ farm: string; seeded: boolean }>()
const { data, error, loading, operate } = useEnergyWorkbench(props.farm, () => props.seeded)
const drawerOpen = ref(false)
const selected = ref('')
const confirming = ref(false)
const busy = computed(() => loading.value || confirming.value)
const device = computed(() => data.value?.devices.find(({ id }) => id === selected.value))
const now = ref(Date.now())
let ticker: number | undefined
onMounted(() => {
  ticker = window.setInterval(() => {
    now.value = Date.now()
  }, 1000)
})
onBeforeUnmount(() => {
  if (ticker !== undefined) window.clearInterval(ticker)
})
const snapshot = computed(() =>
  data.value ? sampleEnergyFrame(data.value.telemetry, now.value) : null,
)
const overview = computed(() => summarizeEquipment(data.value?.devices ?? [], snapshot.value))
const outstanding = computed(() => latestOutstandingEvents(data.value?.devices ?? []))
const chartEnd = computed(() => Math.floor(now.value / 1000) * 1000)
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
    ? withDemoGridRequests(energyWindow(data.value.telemetry, chartEnd.value, minutes.value))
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
    ? deviceMonitorWindow(data.value.telemetry, device.value.id, chartEnd.value)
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
const numbers = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 })
const show = (value: number | null | undefined) => (value == null ? '—' : numbers.format(value))
function openDevice(id: string) {
  selected.value = id
  drawerOpen.value = true
}
async function submit(operation: EnergyOperation, label: string) {
  if (busy.value || !props.seeded || !data.value) return
  confirming.value = true
  try {
    await ElMessageBox.confirm(label + '？仅改变 Mock 状态，不连接设备。', '确认模拟操作', {
      type: 'warning',
      confirmButtonText: '确认',
      cancelButtonText: '取消',
    })
  } catch {
    return
  } finally {
    confirming.value = false
  }
  operate(operation, { onSuccess: () => ElMessage.success('模拟操作完成') })
}
</script>

<template>
  <section class="workbench-stack admin-compact-stack equipment-overview">
    <WorkbenchHeader compact title="设备总览" />
    <el-alert v-if="error" :title="error.message" type="error" :closable="false" />
    <el-empty
      v-if="!seeded"
      :description="farm ? '当前风场暂无设备监控演示数据' : '请先在系统配置中选择风场'"
    />
    <template v-else-if="data">
      <div class="equipment-metrics" aria-label="全场状态摘要">
        <WorkbenchPanel compact title="并网控制模式">
          <div class="app-metric">{{ gridMode }}</div>
        </WorkbenchPanel>
        <WorkbenchPanel compact title="并网功率">
          <dl class="equipment-stats">
            <div>
              <dt>有功</dt>
              <dd>{{ show(snapshot?.farm[0]) }} <small>kW</small></dd>
            </div>
            <div>
              <dt>无功</dt>
              <dd>{{ show(snapshot?.farm[1]) }} <small>kvar</small></dd>
            </div>
          </dl>
        </WorkbenchPanel>
        <WorkbenchPanel compact title="机组接入">
          <dl class="equipment-stats">
            <div>
              <dt>并网设备</dt>
              <dd>{{ overview.connected }} / {{ overview.total }}</dd>
            </div>
            <div>
              <dt>通信正常</dt>
              <dd>{{ overview.online }} / {{ overview.total }}</dd>
            </div>
          </dl>
        </WorkbenchPanel>
        <WorkbenchPanel compact title="全场风速">
          <div class="app-metric">{{ show(overview.wind[2]) }} <small>m/s</small></div>
          <div class="app-caption">
            中位数 · P25 {{ show(overview.wind[1]) }} · P75 {{ show(overview.wind[3]) }}
          </div>
        </WorkbenchPanel>
        <DeviceEventSummary class="equipment-events" kind="faults" :events="outstanding.faults" />
        <DeviceEventSummary class="equipment-events" kind="alarms" :events="outstanding.alarms" />
      </div>
      <WorkbenchPanel compact title="全场并网趋势">
        <template #actions>
          <el-segmented
            v-model="minutes"
            size="small"
            :options="periods"
            aria-label="并网趋势时长"
          />
        </template>
        <TurbineMultiAxisTrend
          device="全场"
          :preference="farm + ':overview-trend'"
          :series="trendSeries"
          :extent="trendExtent"
          :legend-items="trendLabels"
          chart-label="全场并网趋势 · 共享时间轴"
          omit-title
        />
      </WorkbenchPanel>
      <DeviceOverviewCards :units="data.devices" @select="openDevice" />
      <DeviceOverviewDrawer
        v-model="drawerOpen"
        :farm="farm"
        :unit="device"
        :frames="deviceFrames"
        :busy="busy"
        :authorization-enabled="data.enabled"
        @operation="submit"
      />
    </template>
    <el-skeleton v-else-if="loading" :rows="5" animated />
  </section>
</template>

<style scoped>
.equipment-overview {
  container-type: inline-size;
}
.equipment-metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--app-space-3);
}
@container (min-width: 53rem) {
  .equipment-metrics {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
@container (min-width: 53rem) and (max-width: 65.999rem) {
  .equipment-events {
    grid-column: span 2;
  }
}
@container (min-width: 66rem) {
  .equipment-metrics {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr) minmax(0, 1fr) minmax(0, 1.15fr) repeat(
        2,
        minmax(0, 1.8fr)
      );
  }
}
@container (max-width: 26rem) {
  .equipment-metrics {
    grid-template-columns: minmax(0, 1fr);
  }
}
.equipment-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  margin: 0;
  gap: var(--app-space-2);
}
.equipment-stats dt,
small {
  font-size: var(--app-font-caption);
  color: var(--app-text-secondary);
}
.equipment-stats dd {
  margin: var(--app-space-1) 0 0;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--app-text-primary);
}
</style>
