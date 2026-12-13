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
  verticalTrendStroke,
  waveformLine,
  waveformTrendStroke,
  workbenchTrendPalette,
} from '../../utils/chartTheme'

const props = defineProps<{
  frames: readonly EnergyFrame[]
  minutes: EnergyMinutes
  take: boolean
  cursor?: EnergyCursor
  monitoring?: boolean
  preferenceScope: string
}>()
defineEmits<{ timeCursor: [at?: number] }>()
const axes = ['kW', 'kvar', 'm/s'] as const
const series = [
  { name: '并网有功', axis: 0, pattern: 'solid', symbol: 'circle' },
  { name: '并网无功', axis: 1, pattern: [7, 3], symbol: 'diamond' },
  { name: '机舱风速中位数', axis: 2, pattern: 'dotted', symbol: 'triangle' },
  { name: '有功指令', axis: 0, pattern: [13, 5], symbol: 'rect' },
  { name: '无功指令', axis: 1, pattern: [4, 3, 1, 3], symbol: 'roundRect' },
] as const
const label = computed(() =>
  props.monitoring
    ? '全场并网趋势：有功、无功、风速和 AGC / AVC 指令'
    : props.take
      ? '全场并网趋势：录波，有功及无功实测与指令、机舱风速'
      : '全场并网趋势：最近' +
        (props.minutes === 60 ? '1小时' : props.minutes + '分钟') +
        '，有功及无功实测与指令、机舱风速',
)
const option = computed<EChartsOption>(() => {
  const base = baseChartOption()
  const palette = workbenchTrendPalette()
  const text = baseAxisLabel()
  const start = props.frames[0]?.at
  const end = props.frames[props.frames.length - 1]?.at
  const stride = Math.max(1, Math.ceil(props.frames.length / 13))
  return {
    ...base,
    legend: workbenchTrendLegend(base.textStyle),
    tooltip: { ...base.tooltip, confine: true },
    grid: { top: 58, bottom: 28, left: 82, right: 47 },
    xAxis: {
      type: 'time',
      min: start,
      max: end === start && end !== undefined ? end + 1000 : end,
      splitNumber: 5,
      axisLabel: { ...text, hideOverlap: true, formatter: '{HH}:{mm}:{ss}' },
      axisPointer: { snap: true },
    },
    yAxis: axes.map((name, i) => ({
      type: 'value',
      name,
      scale: true,
      position: i < 2 ? 'left' : 'right',
      offset: i % 2 ? 44 : 0,
      splitNumber: 4,
      axisLabel: { ...text, color: palette[i], hideOverlap: true },
      axisLine: { show: true, lineStyle: { color: verticalTrendStroke(palette[i]!) } },
      nameTextStyle: { ...text, color: palette[i] },
      splitLine: { ...baseSplitLine(), show: i === 0 },
    })),
    series: series
      .map((item, i) => ({ ...item, color: palette[i]!, i: i >= 3 ? i + 1 : i }))
      .map(({ name, axis, pattern, symbol, color, i }) => {
        const data = props.frames.map((frame) => [frame.at, frame.farm[i] ?? null])
        return {
          ...waveformLine,
          name: props.monitoring && i >= 4 ? (i === 4 ? 'AGC 指令' : 'AVC 指令') : name,
          symbol,
          yAxisIndex: axis,
          showSymbol: true,
          symbolSize: (_value, params) =>
            params.dataIndex % stride === 0 || params.dataIndex === props.frames.length - 1 ? 5 : 0,
          lineStyle: {
            color: waveformTrendStroke(color, data),
            width: i >= 4 ? 2.5 : 1.5,
            type: typeof pattern === 'string' ? pattern : [...pattern],
          },
          itemStyle: { color },
          ...(i >= 4 ? { step: 'end' as const } : {}),
          tooltip: {
            valueFormatter: (value) => (typeof value === 'number' ? value + ' ' + axes[axis] : '—'),
          },
          data,
        }
      }),
  }
})
</script>

<template>
  <WorkbenchChart
    class="farm-trend-chart"
    :option="option"
    :label="label"
    :last-sample="frames[frames.length - 1]?.at"
    :legend-preference="preferenceScope"
    merge-live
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
