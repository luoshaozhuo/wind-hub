<script setup lang="ts">
import { computed } from 'vue'
import type { EChartsOption } from 'echarts'
import { useTrendPreference } from '../../composables/useTrendPreference'
import { analysisPoints } from '../../domain/workbench'
import type { TurbineTrendSeries } from '../../domain/turbineScope'
import type { TimeRange } from '../../domain/sampleRange'
import {
  baseAxisLabel,
  baseAxisLine,
  baseChartOption,
  baseSplitLine,
  verticalTrendStroke,
  waveformLine,
  waveformTrendStroke,
  workbenchTrendPalette,
} from '../../utils/chartTheme'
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
const titleFor = (pointId: string) => metrics.find(({ id }) => id === pointId)?.label ?? pointId
const palette = workbenchTrendPalette()
const seriesColor = (id: string) => palette[metrics.findIndex((metric) => metric.id === id)]!
function toggle(point: string) {
  hidden.value = hidden.value.includes(point)
    ? hidden.value.filter((id) => id !== point)
    : [...hidden.value, point]
}
const axisKey = ({ axisGroup, pointId }: TurbineTrendSeries) => axisGroup ?? pointId
const axes = computed(() => [
  ...new Map(props.series.map((series) => [axisKey(series), series])).values(),
])
const visibleAxes = computed(() => new Set(shown.value.map(axisKey)))
const axisSpacing = 38
const axisLabel = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 })
const option = computed<EChartsOption>(() => {
  const base = baseChartOption()
  const text = baseAxisLabel()
  const axisCount = axes.value.length
  const day = props.extent && props.extent.to - props.extent.from > 3_600_000
  return {
    ...base,
    title: props.omitTitle
      ? undefined
      : {
          text: props.device,
          left: 'center',
          top: 3,
          textStyle: { ...base.textStyle, fontWeight: 'normal' },
        },
    tooltip: { ...base.tooltip, trigger: 'axis', confine: true, axisPointer: { type: 'line' } },
    ...(props.zoom && axisCount
      ? { dataZoom: [{ type: 'inside', filterMode: 'none', xAxisIndex: 0 }] }
      : {}),
    grid: {
      top: props.omitTitle ? 27 : 46,
      bottom: 26,
      left: 43 + Math.floor(Math.max(0, axisCount - 1) / 2) * axisSpacing,
      right: axisCount > 1 ? 43 + Math.floor((axisCount - 2) / 2) * axisSpacing : 13,
    },
    xAxis: {
      type: 'time',
      min: props.extent?.from,
      max: props.extent?.to,
      splitNumber: 3,
      axisLine: { ...baseAxisLine(), onZero: false },
      axisPointer: { snap: true },
      axisLabel: {
        ...text,
        hideOverlap: true,
        formatter: day ? '{MM}-{dd} {HH}:{mm}' : '{HH}:{mm}:{ss}',
      },
    },
    yAxis: axes.value.map((metric, i) => {
      const id = axisKey(metric)
      const color = seriesColor(id)
      return {
        show: visibleAxes.value.has(id),
        type: 'value',
        scale: true,
        position: i % 2 ? 'right' : 'left',
        offset: Math.floor(i / 2) * axisSpacing,
        name: metric.unit,
        nameGap: 10,
        nameTextStyle: { ...text, color },
        axisLine: {
          show: true,
          onZero: false,
          lineStyle: { color: verticalTrendStroke(color) },
        },
        splitNumber: 3,
        axisLabel: {
          ...text,
          color,
          hideOverlap: true,
          formatter: (v: number) => axisLabel.format(v),
        },
        splitLine: { ...baseSplitLine(), show: id === visibleAxes.value.values().next().value },
      }
    }),
    series: shown.value.map((metric) => {
      const { pointId, unit, data, dashed } = metric
      const color = seriesColor(pointId)
      return {
        ...waveformLine,
        id: pointId,
        name: titleFor(pointId),
        xAxisIndex: 0,
        yAxisIndex: axes.value.findIndex((axis) => axisKey(axis) === axisKey(metric)),
        itemStyle: { color },
        lineStyle: {
          color: waveformTrendStroke(color, data),
          width: dashed ? 2 : 1.5,
          type: dashed ? ('dashed' as const) : ('solid' as const),
        },
        ...(dashed ? { step: 'end' as const } : {}),
        showSymbol: data.length === 1,
        data: [...data],
        tooltip: {
          valueFormatter: (v: unknown) => (typeof v === 'number' ? v + ' ' + unit : '—'),
        },
      }
    }),
    ...(!shown.value.length
      ? {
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
    },
)
</script>

<template>
  <article class="multi-axis-turbine">
    <div class="multi-axis-legend" role="group" :aria-label="device + '图例'">
      <el-check-tag
        v-for="{ pointId, dashed } in series"
        :key="pointId"
        :checked="!hidden.includes(pointId)"
        @change="toggle(pointId)"
      >
        <span
          class="trend-key"
          :class="{ 'is-dashed': dashed }"
          :style="{ color: seriesColor(pointId) }"
          aria-hidden="true"
        />
        {{ titleFor(pointId) }}
      </el-check-tag>
    </div>
    <WorkbenchChart
      :option="option"
      :label="chartLabel ?? device + ' · 共享时间轴趋势'"
      :class="{ 'turbine-trend-wide': omitTitle }"
      :last-sample="extent?.to"
      :structure-key="shown.map(({ pointId }) => pointId).join(',') + ':' + zoom"
      :time-cursor="cursorBinding"
      merge-live
      link-time-cursor
      @time-cursor="$emit('timeCursor', $event)"
    />
  </article>
</template>

<style scoped>
.multi-axis-turbine {
  border: 1px solid var(--app-border-soft);
  border-radius: var(--app-control-radius);
  min-width: 0;
  overflow: hidden;
}
.multi-axis-legend {
  display: flex;
  flex-wrap: wrap;
  gap: var(--app-space-1);
  padding: var(--app-space-2);
}
.multi-axis-legend .el-check-tag {
  font-size: var(--app-font-caption);
}
.trend-key {
  display: inline-block;
  inline-size: var(--app-space-2);
  margin-inline-end: var(--app-space-1);
  border-block-start: 2px solid currentColor;
  vertical-align: middle;
}
.multi-axis-turbine .workbench-chart {
  height: var(--app-chart-height-sm);
}
.trend-key.is-dashed {
  border-block-start-style: dashed;
}
.multi-axis-turbine .turbine-trend-wide {
  height: var(--app-chart-height-md);
}
</style>
