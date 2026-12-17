<script setup lang="ts">
import { computed } from 'vue'
import type { EChartsOption, LineSeriesOption } from 'echarts'
import { useTrendPreference } from '../../composables/useTrendPreference'
import { trendAxisKey as axisKey } from '../../domain/trendAxisPolicy'
import { observedTrendMax } from '../../domain/energyAxisRange'
import { analysisPoints } from '../../domain/workbench'
import type { TurbineTrendSeries } from '../../domain/turbineScope'
import type { TimeRange } from '../../domain/sampleRange'
import {
  baseAxisLabel,
  baseChartOption,
  waveformLine,
  trendLaneHeights,
  type TrendLaneHeight,
  workbenchTrendLanes,
  workbenchTrendLegend,
  workbenchLaneTooltip,
  workbenchTrendPalette,
  workbenchYGradient,
} from '../../utils/chartTheme'
import { formatMeasurement } from '../../utils/format'
import WorkbenchChart from './WorkbenchChart.vue'

const props = defineProps<{
  device: string
  preference: string
  series: readonly TurbineTrendSeries[]
  extent?: TimeRange | null
  zoom?: boolean
  chartLabel?: string
  legendItems?: readonly { id: string; label: string }[]
  omitTitle?: boolean
  viewportHeight?: number
  laneHeight?: TrendLaneHeight
  axisRanges?: Readonly<Partial<Record<string, { min: number; max: number }>>>
  ratedKw?: number
  showMaximum?: boolean
  cursor?: { at: number; source: string }
}>()
defineEmits<{ timeCursor: [at?: number] }>()
const metrics = props.legendItems ?? analysisPoints
const hidden = useTrendPreference<string>(
  () => JSON.stringify([props.preference, props.device]),
  metrics.map(({ id }) => id),
  [],
)
const shown = computed(() => props.series.filter(({ pointId }) => !hidden.value.includes(pointId)))
const scaleKey = computed(() =>
  Object.keys(props.axisRanges ?? {})
    .sort()
    .join(','),
)
const titleFor = (pointId: string) => metrics.find(({ id }) => id === pointId)?.label ?? pointId
const palette = workbenchTrendPalette(Math.max(6, metrics.length))
const seriesColor = (id: string) => palette[metrics.findIndex((metric) => metric.id === id)]!
function changeLegend(selection: Record<string, boolean>) {
  const current = new Set(props.series.map(({ pointId }) => pointId))
  hidden.value = [
    ...hidden.value.filter((id) => !current.has(id)),
    ...props.series
      .filter(({ pointId }) => selection[titleFor(pointId)] === false)
      .map(({ pointId }) => pointId),
  ]
}
const axes = computed(() => [
  ...new Map(props.series.map((series) => [axisKey(series), series])).values(),
])
const visibleAxes = computed(() => new Set(shown.value.map(axisKey)))
const renderedAxes = computed(() =>
  axes.value.filter((axis) => visibleAxes.value.has(axisKey(axis))),
)
const chartTop = 45
const chartHeight = computed(() => {
  const laneCount = props.laneHeight ? renderedAxes.value.length : axes.value.length
  const pitch = props.laneHeight ? trendLaneHeights[props.laneHeight] : props.omitTitle ? 86 : 82
  return props.viewportHeight ?? chartTop + 24 + Math.max(1, laneCount) * pitch
})
const option = computed<EChartsOption>(() => {
  const base = baseChartOption()
  const text = baseAxisLabel()
  const axisCount = renderedAxes.value.length
  const day = props.extent && props.extent.to - props.extent.from > 3_600_000
  return {
    ...base,
    title: props.omitTitle
      ? undefined
      : {
          text: props.device,
          left: 10,
          top: 7,
          textStyle: { ...base.textStyle, fontWeight: 'normal' },
        },
    legend: {
      ...workbenchTrendLegend({ ...base.textStyle, fontSize: text.fontSize }),
      left: props.omitTitle ? 12 : 75,
      right: 10,
      top: 7,
      itemWidth: 15,
      itemHeight: 8,
      itemGap: 8,
      selected: Object.fromEntries(
        props.series.map(({ pointId }) => [titleFor(pointId), !hidden.value.includes(pointId)]),
      ),
    },
    tooltip: workbenchLaneTooltip(props.series.map(({ unit }) => unit)),
    ...(props.zoom && axisCount
      ? {
          dataZoom: [
            { type: 'inside', filterMode: 'none', xAxisIndex: renderedAxes.value.map((_, i) => i) },
          ],
        }
      : {}),
    ...workbenchTrendLanes(
      (axisCount ? renderedAxes.value : axes.value.slice(0, 1)).map((axis) => ({
        unit: axis.unit,
        color: seriesColor(axisKey(axis)),
        ...props.axisRanges?.[axisKey(axis)],
      })),
      {
        top: chartTop,
        height: chartHeight.value,
        laneGap: 30,
        axisInset: 7,
        from: props.extent?.from,
        to: props.extent?.to,
        format: day ? '{MM}-{dd} {HH}:{mm}' : '{HH}:{mm}',
      },
    ),
    visualMap: props.series.map((metric, i) =>
      workbenchYGradient(
        i,
        seriesColor(metric.pointId),
        shown.value
          .filter((item) => axisKey(item) === axisKey(metric))
          .flatMap((item) => item.data),
        props.axisRanges?.[axisKey(metric)],
      ),
    ),
    series: props.series.map((metric): LineSeriesOption => {
      const { pointId, unit, data, dashed } = metric
      const color = seriesColor(pointId)
      const axisIndex = renderedAxes.value.findIndex((axis) => axisKey(axis) === axisKey(metric))
      const visible = !hidden.value.includes(pointId)
      const maximum =
        visible && props.showMaximum ? observedTrendMax(data, props.extent) : undefined
      const rated =
        visible &&
        axisKey(metric) === 'measuredKw' &&
        shown.value.find((item) => axisKey(item) === 'measuredKw') === metric &&
        typeof props.ratedKw === 'number' &&
        Number.isFinite(props.ratedKw) &&
        props.ratedKw > 0
          ? props.ratedKw
          : undefined
      const references = [
        ...(rated === undefined
          ? []
          : [{ name: '额定', yAxis: rated, lineStyle: { color: text.color } }]),
        ...(maximum === undefined ? [] : [{ name: '最大', yAxis: maximum }]),
      ]
      return {
        ...waveformLine,
        clip: true,
        id: pointId,
        name: titleFor(pointId),
        xAxisIndex: Math.max(0, axisIndex),
        yAxisIndex: Math.max(0, axisIndex),
        itemStyle: { color },
        lineStyle: {
          width: dashed ? 2 : 1.5,
          type: dashed ? ('dashed' as const) : ('solid' as const),
        },
        ...(dashed ? { step: 'end' as const } : {}),
        showSymbol: data.length === 1,
        data: visible ? [...data] : [],
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { type: 'dotted', color, opacity: 0.8 },
          label: {
            formatter: ({ name, value }) =>
              name + ' ' + (typeof value === 'number' ? formatMeasurement(value, 7) : '—'),
            color: text.color,
            position: 'insideEndTop',
          },
          data: references,
        },
        tooltip: {
          valueFormatter: (v: unknown) => (typeof v === 'number' ? v + ' ' + unit : '—'),
        },
      }
    }),
    ...(!shown.value.length
      ? {
          xAxis: { show: false, type: 'time' },
          yAxis: { show: false, type: 'value' },
          graphic: {
            type: 'text',
            top: 'middle',
            left: 'center',
            style: { text: '从图例选择变量', fill: text.color },
          },
        }
      : {}),
  }
})
const cursorBinding = computed(
  () =>
    props.cursor && {
      at: props.cursor.at,
      index: shown.value[0]?.data.findIndex(([at]) => at === props.cursor?.at) ?? -1,
      source: props.cursor.source === props.device,
      seriesIndex: props.series.findIndex(({ pointId }) => pointId === shown.value[0]?.pointId),
    },
)
</script>

<template>
  <article class="multi-axis-turbine">
    <WorkbenchChart
      :option="option"
      :label="chartLabel ?? device + ' · 共享时间轴趋势'"
      :style="{ '--trend-lanes-height': chartHeight + 'px' }"
      :last-sample="extent?.to"
      :structure-key="shown.map(({ pointId }) => pointId).join(',') + ':' + zoom + ':' + scaleKey"
      :time-cursor="cursorBinding"
      merge-live
      link-time-cursor
      @legend-change="changeLegend"
      @time-cursor="$emit('timeCursor', $event)"
    />
  </article>
</template>

<style scoped>
.multi-axis-turbine {
  border: var(--app-line-thin) var(--app-border-soft);
  border-radius: var(--app-control-radius);
  min-width: 0;
  overflow: hidden;
  background: var(--app-bg-surface);
}
.multi-axis-turbine .workbench-chart {
  height: var(--trend-lanes-height);
}
</style>
