<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight, Compass, DataLine, Lightning, WindPower } from '@element-plus/icons-vue'
import type { EChartsOption } from 'echarts'
import WorkbenchChart from './WorkbenchChart.vue'
import WorkbenchPanel from './WorkbenchPanel.vue'
import { sampleFarmTrend, summarizeFarmDevices } from '../../domain/energyFarmOverview'
import type { EnergyTrendHours, FarmOverviewDevice } from '../../domain/energyFarmOverview'
import {
  baseAxisLabel,
  baseAxisLine,
  baseChartOption,
  baseSplitLine,
  waveformLine,
} from '../../utils/chartTheme'

const props = defineProps<{
  devices: readonly FarmOverviewDevice[]
  hours: EnergyTrendHours
  end: number
  measuredKw: number
  measuredKvar: number
  metMast: { windSpeed: number; direction: number; temperature: number }
}>()
const emit = defineEmits<{ 'update:hours': [hours: EnergyTrendHours] }>()
const summary = computed(() => summarizeFarmDevices(props.devices))
const detail = ref<'all' | 'online' | 'ready' | 'blocked'>()
const selected = computed({
  get: () => detail.value !== undefined,
  set: (open: boolean) => {
    if (!open) detail.value = undefined
  },
})
const scopeLabels = {
  all: '全部机组',
  online: '通信正常机组',
  ready: '可控机组',
  blocked: '不可控机组',
}
const detailRows = computed(() =>
  detail.value === undefined || detail.value === 'all'
    ? props.devices
    : summary.value[detail.value],
)
const number = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 })
const fmt = (value?: number) =>
  value !== undefined && Number.isFinite(value) ? number.format(value) : '—'
const deg = computed(() => {
  const value = props.metMast.direction
  if (!Number.isFinite(value)) return '—'
  const index = Math.round((((value % 360) + 360) % 360) / 45) % 8
  return (
    ['北', '东北', '东', '东南', '南', '西南', '西', '西北'][index] + '风 · ' + fmt(value) + '°'
  )
})
const statsLabels = [
  ['最小', '最小值'],
  ['P25', '下四分位数'],
  ['中位数', '中位数'],
  ['P75', '上四分位数'],
  ['最大', '最大值'],
]
const boxStyle = computed(() => {
  const [min, low, middle, high, max] = summary.value.wind
  const pos = (value?: number) =>
    value === undefined || min === undefined || max === undefined || max === min
      ? 50
      : ((value - min) / (max - min)) * 100
  return {
    '--wind-low': pos(low) + '%',
    '--wind-high': pos(high) + '%',
    '--wind-middle': pos(middle) + '%',
  }
})
const ranges = [
  { label: '1 小时', value: 1 },
  { label: '1 天', value: 24 },
  { label: '1 周', value: 168 },
]
const metrics = [
  { name: '并网有功', unit: 'kW' },
  { name: '并网无功', unit: 'kvar' },
  { name: '机舱风速中位数', unit: 'm/s' },
  { name: '气温', unit: '°C' },
] as const
function selectHours(value: unknown) {
  if (value === 1 || value === 24 || value === 168) emit('update:hours', value)
}
const option = computed<EChartsOption>(() => {
  const base = baseChartOption()
  const rows = sampleFarmTrend(props.end, props.hours, [
    props.measuredKw,
    props.measuredKvar,
    summary.value.wind[2],
    props.metMast.temperature,
  ])
  const axisText = baseAxisLabel()
  return {
    ...base,
    legend: { type: 'scroll', icon: 'roundRect', left: 'center', top: 2, textStyle: axisText },
    grid: { top: 64, bottom: 14, left: 64, right: 66, containLabel: true },
    tooltip: { ...base.tooltip, axisPointer: { type: 'line' }, confine: true },
    xAxis: {
      type: 'time',
      splitNumber: 5,
      min: rows[0]!.at,
      max: props.end,
      axisLabel: {
        ...axisText,
        hideOverlap: true,
        formatter: props.hours === 1 ? '{HH}:{mm}' : props.hours === 24 ? '{HH}:{mm}' : '{MM}-{dd}',
      },
      axisLine: baseAxisLine(),
    },
    yAxis: metrics.map(({ unit }, index) => ({
      type: 'value',
      name: unit,
      nameGap: 12,
      nameTextStyle: { ...axisText, color: base.color[index] },
      axisLabel: { ...axisText, color: base.color[index], hideOverlap: true },
      axisLine: baseAxisLine(),
      position: index < 2 ? 'left' : 'right',
      offset: index === 1 || index === 3 ? 49 : 0,
      scale: true,
      splitNumber: 4,
      splitLine: { ...baseSplitLine(), show: index === 0 },
    })),
    series: metrics.map(({ name, unit }, index) => ({
      ...waveformLine,
      name,
      yAxisIndex: index,
      encode: { x: 0, y: 1, tooltip: [1] },
      showSymbol: false,
      emphasis: { focus: 'series' },
      ...(index === 0 ? { areaStyle: { opacity: 0.11 } } : {}),
      tooltip: {
        valueFormatter: (value) => fmt(typeof value === 'number' ? value : undefined) + ' ' + unit,
      },
      data: rows.map((row) => [row.at, row.values[index] ?? null]),
    })),
  }
})
</script>

<template>
  <section class="farm-overview" aria-label="全场运行概览">
    <div class="farm-kpis">
      <WorkbenchPanel compact title="机组状态" class="farm-kpi-card">
        <template #title
          ><el-icon><WindPower /></el-icon>机组状态</template
        >
        <div class="farm-status-main">
          <el-button text aria-label="查看通信正常机组" @click="detail = 'online'">
            <b>{{ summary.online.length }}</b
            ><span>通信正常</span>
          </el-button>
          <span class="farm-status-divider">/</span>
          <el-button text aria-label="查看全部机组" @click="detail = 'all'">
            <b>{{ devices.length }}</b
            ><span>全部机组</span>
          </el-button>
        </div>
        <div class="farm-status-list">
          <el-button
            plain
            type="success"
            aria-label="查看可控机组"
            title="通信正常且远程就绪；P / Q 授权另计"
            @click="detail = 'ready'"
          >
            <span
              >可控 <strong>{{ summary.ready.length }}</strong></span
            ><el-icon><ArrowRight /></el-icon>
          </el-button>
          <el-button
            plain
            type="warning"
            aria-label="查看不可控机组"
            title="通信正常但当前不可控的机组"
            @click="detail = 'blocked'"
          >
            <span
              >不可控 <strong>{{ summary.blocked.length }}</strong></span
            ><el-icon><ArrowRight /></el-icon>
          </el-button>
        </div>
      </WorkbenchPanel>
      <WorkbenchPanel compact title="功率分布" class="farm-kpi-card">
        <template #title
          ><el-icon><Lightning /></el-icon>功率分布</template
        >
        <dl class="farm-measures">
          <div>
            <dt>可控有功 / 并网总有功</dt>
            <dd>
              <b>{{ fmt(summary.readyKw) }}</b> / {{ fmt(measuredKw) }} <small>kW</small>
            </dd>
          </div>
          <div>
            <dt>可控无功 / 不可控无功</dt>
            <dd>
              <b>{{ fmt(summary.readyKvar) }}</b> / {{ fmt(summary.blockedKvar) }}
              <small>kvar</small>
            </dd>
          </div>
        </dl>
      </WorkbenchPanel>
      <WorkbenchPanel compact title="机舱平均风速" class="farm-kpi-card">
        <template #title
          ><el-icon><DataLine /></el-icon>机舱平均风速</template
        >
        <div class="farm-wind-primary">
          <b>{{ fmt(summary.wind[2]) }}</b> <small>m/s · 中位数</small>
        </div>
        <div
          v-if="summary.wind[2] !== undefined"
          class="farm-wind-spread"
          :style="boxStyle"
          aria-hidden="true"
        >
          <span /><i />
        </div>
        <dl class="farm-quartiles">
          <div v-for="([key, title], i) in statsLabels" :key="key" :title="title">
            <dt>{{ key }}</dt>
            <dd>{{ fmt(summary.wind[i]) }}</dd>
          </div>
        </dl>
      </WorkbenchPanel>
      <WorkbenchPanel compact title="测风塔" class="farm-kpi-card">
        <template #title
          ><el-icon><Compass /></el-icon>测风塔</template
        >
        <dl class="farm-measures farm-mast">
          <div>
            <dt>平均风速</dt>
            <dd>
              <b>{{ fmt(metMast.windSpeed) }}</b> <small>m/s</small>
            </dd>
          </div>
          <div>
            <dt>风向</dt>
            <dd>{{ deg }}</dd>
          </div>
          <div>
            <dt>气温</dt>
            <dd>{{ fmt(metMast.temperature) }} <small>°C</small></dd>
          </div>
        </dl>
      </WorkbenchPanel>
    </div>
    <WorkbenchPanel compact title="全场并网趋势">
      <template #actions>
        <el-segmented
          aria-label="全场趋势时间范围"
          :options="ranges"
          :model-value="hours"
          @change="selectHours"
        />
      </template>
      <WorkbenchChart
        class="farm-trend-chart"
        :option="option"
        :label="
          '全场并网趋势：最近' +
          (hours === 1 ? '1小时' : hours === 24 ? '1天' : '1周') +
          '，并网有功、并网无功、机舱风速中位数、气温'
        "
      />
    </WorkbenchPanel>
    <el-drawer
      v-model="selected"
      :title="detail ? scopeLabels[detail] : '机组状态'"
      size="min(100%, var(--app-drawer-width-sm))"
      append-to-body
      destroy-on-close
    >
      <el-table
        :data="detailRows"
        aria-label="机组状态明细"
        size="small"
        empty-text="无符合条件的机组"
      >
        <el-table-column prop="id" label="机组" min-width="92" />
        <el-table-column prop="group" label="分组" min-width="86" />
        <el-table-column label="通信 / 能力" min-width="130">
          <template #default="{ row }">
            <el-tag
              :type="!row.communicating ? 'info' : row.ready ? 'success' : 'warning'"
              effect="plain"
            >
              {{ !row.communicating ? '通信中断' : row.ready ? '可控' : '在线不可控' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="P / Q 授权" min-width="114">
          <template #default="{ row }">{{
            row.communicating
              ? (row.authorized.P ? '开' : '关') + ' / ' + (row.authorized.Q ? '开' : '关')
              : '—'
          }}</template>
        </el-table-column>
        <el-table-column label="状态说明" min-width="144">
          <template #default="{ row }">{{
            row.reason || (row.communicating && row.ready ? '运行正常' : '—')
          }}</template>
        </el-table-column>
      </el-table>
    </el-drawer>
  </section>
</template>

<style scoped>
.farm-overview {
  display: grid;
  container-type: inline-size;
  gap: var(--app-space-3);
  min-width: 0;
}
.farm-kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--app-space-3);
}
.farm-kpi-card {
  min-width: 0;
  --el-card-padding: var(--app-space-3);
}
.farm-kpi-card :deep(.app-panel-title) {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
}
.farm-kpi-card :deep(.app-panel-title .el-icon) {
  color: var(--app-action-primary);
}
.farm-overview b,
.farm-overview dd {
  font-variant-numeric: tabular-nums;
}
.farm-status-main,
.farm-status-list {
  display: flex;
  align-items: center;
  gap: var(--app-space-1);
}
.farm-status-main .el-button {
  justify-content: flex-start;
  padding-inline: var(--app-space-1);
  height: auto;
}
.farm-status-main .el-button :deep(span) {
  display: grid;
  text-align: start;
  gap: var(--app-space-1);
}
.farm-status-main b,
.farm-wind-primary b {
  line-height: 1;
  font-size: var(--app-font-metric);
  color: var(--app-text-primary);
}
.farm-status-main span:not(.farm-status-divider),
.farm-status-divider,
.farm-wind-primary small {
  color: var(--app-text-secondary);
}
.farm-status-divider {
  align-self: flex-start;
}
.farm-status-list {
  margin-block-start: var(--app-space-2);
}
.farm-status-list .el-button {
  padding-inline: var(--app-space-1);
  flex: 1 1 auto;
  margin-inline-start: 0;
}
.farm-measures,
.farm-quartiles {
  display: grid;
  gap: var(--app-space-2);
  margin: 0;
}
.farm-measures dt,
.farm-quartiles dt {
  color: var(--app-text-secondary);
  font-size: var(--app-font-caption);
}
.farm-measures dd,
.farm-quartiles dd {
  color: var(--app-text-primary);
  margin: 0;
}
.farm-measures dd b {
  color: var(--app-action-primary);
  font-size: var(--app-font-panel-title);
}
.farm-measures small {
  color: var(--app-text-secondary);
}
.farm-mast > div {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: var(--app-space-2);
}
.farm-wind-spread {
  position: relative;
  margin: var(--app-space-2) 0;
  border-block-start: 1px solid var(--app-border);
  height: var(--app-space-1);
}
.farm-wind-spread span {
  position: absolute;
  inset-inline-start: var(--wind-low);
  inset-inline-end: calc(100% - var(--wind-high));
  inset-block-start: calc(-1 * var(--app-space-1) / 2);
  height: var(--app-space-1);
  border-radius: var(--app-control-radius);
  background: var(--el-color-primary-light-5);
}
.farm-wind-spread i {
  position: absolute;
  inset-inline-start: var(--wind-middle);
  inset-block-start: calc(-1 * var(--app-space-1));
  width: 2px;
  height: calc(2 * var(--app-space-1));
  background: var(--app-action-primary);
}
.farm-quartiles {
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: var(--app-space-1);
}
.farm-quartiles dd {
  font-size: var(--app-font-label);
}
.farm-trend-chart {
  height: var(--app-chart-height-lg);
}
@container (max-width: 53rem) {
  .farm-kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@container (max-width: 27rem) {
  .farm-kpis {
    grid-template-columns: minmax(0, 1fr);
  }
  .farm-trend-chart {
    height: var(--app-chart-height-md);
  }
}
</style>
