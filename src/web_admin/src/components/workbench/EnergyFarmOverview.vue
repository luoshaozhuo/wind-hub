<script setup lang="ts">
import { computed } from 'vue'
import type { EChartsOption } from 'echarts'
import WorkbenchChart from './WorkbenchChart.vue'
import type { EnergyCursor, EnergyFrame, EnergyMinutes } from '../../domain/energyTelemetry'
import {
  baseAxisLabel,
  baseChartOption,
  baseSplitLine,
  workbenchTrendLegend,
  waveformLine,
} from '../../utils/chartTheme'

const props = defineProps<{
  frames: readonly EnergyFrame[]
  minutes: EnergyMinutes
  take: boolean
  cursor?: EnergyCursor
  monitoring?: boolean
}>()
defineEmits<{ timeCursor: [at?: number] }>()
const axes = ['kW', 'kvar', 'm/s', '°C'] as const
const series = [
  { name: '并网有功', axis: 0, pattern: 'solid', symbol: 'circle' },
  { name: '并网无功', axis: 1, pattern: [7, 3], symbol: 'diamond' },
  { name: '机舱风速中位数', axis: 2, pattern: 'dotted', symbol: 'triangle' },
  { name: '气温', axis: 3, pattern: [10, 3, 2, 3], symbol: 'pin' },
  { name: '有功指令', axis: 0, pattern: [13, 5], symbol: 'rect' },
  { name: '无功指令', axis: 1, pattern: [4, 3, 1, 3], symbol: 'roundRect' },
] as const
const label = computed(() =>
  props.monitoring
    ? '全场并网趋势：有功、无功、风速和 AGC / AVC 指令'
    : props.take
      ? '全场并网趋势：录波，有功及无功实测与指令、机舱风速、气温'
      : '全场并网趋势：最近' +
        (props.minutes === 60 ? '1小时' : props.minutes + '分钟') +
        '，有功及无功实测与指令、机舱风速、气温',
)
const option = computed<EChartsOption>(() => {
  const base = baseChartOption()
  const text = baseAxisLabel()
  const start = props.frames[0]?.at
  const end = props.frames[props.frames.length - 1]?.at
  const stride = Math.max(1, Math.ceil(props.frames.length / 13))
  return {
    ...base,
    legend: workbenchTrendLegend(base.textStyle),
    tooltip: { ...base.tooltip, confine: true },
    grid: { top: 58, bottom: 28, left: 82, right: 84 },
    xAxis: {
      type: 'time',
      min: start,
      max: end === start && end !== undefined ? end + 1000 : end,
      splitNumber: 5,
      axisLabel: { ...text, hideOverlap: true, formatter: '{HH}:{mm}:{ss}' },
      axisPointer: { snap: true },
    },
    yAxis: (props.monitoring ? axes.slice(0, 3) : axes).map((name, i) => ({
      type: 'value',
      name,
      scale: true,
      position: i < 2 ? 'left' : 'right',
      offset: i % 2 ? 44 : 0,
      splitNumber: 4,
      axisLabel: { ...text, color: base.color[i], hideOverlap: true },
      nameTextStyle: { ...text, color: base.color[i] },
      splitLine: { ...baseSplitLine(), show: i === 0 },
    })),
    series: series
      .map((item, i) => ({ ...item, i }))
      .filter(({ i }) => !props.monitoring || i !== 3)
      .map(({ name, axis, pattern, symbol, i }) => ({
        ...waveformLine,
        name: props.monitoring && i >= 4 ? (i === 4 ? 'AGC 指令' : 'AVC 指令') : name,
        symbol,
        yAxisIndex: axis,
        showSymbol: true,
        symbolSize: (_value, params) =>
          params.dataIndex % stride === 0 || params.dataIndex === props.frames.length - 1 ? 5 : 0,
        lineStyle: {
          width: i >= 4 ? 2.5 : 1.5,
          type: typeof pattern === 'string' ? pattern : [...pattern],
        },
        itemStyle: { color: base.color[axis] },
        ...(i >= 4 ? { step: 'end' as const } : {}),
        tooltip: {
          valueFormatter: (value) => (typeof value === 'number' ? value + ' ' + axes[axis] : '—'),
        },
        data: props.frames.map((frame) => [frame.at, frame.farm[i] ?? null]),
      })),
  }
})
</script>

<template>
  <WorkbenchChart
    class="farm-trend-chart"
    :option="option"
    :label="label"
    link-time-cursor
    :time-cursor="cursor && { at: cursor.at, index: cursor.index, source: cursor.id === 'farm' }"
    @time-cursor="$emit('timeCursor', $event)"
  />
</template>

<style scoped>
.farm-trend-chart {
  min-width: 0;
  height: var(--app-chart-height-lg);
}
</style>
