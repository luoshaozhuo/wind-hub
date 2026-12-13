<script setup lang="ts">
import { computed } from 'vue'
import type { EChartsOption } from 'echarts'
import { useTrendPreference } from '../../composables/useTrendPreference'
import { analysisPoints } from '../../domain/workbench'
import type { TurbineTrendSeries } from '../../domain/turbineScope'
import type { TimeRange } from '../../domain/sampleRange'
import {
  baseAxisLabel,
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
const rows = computed(() => {
  const groups = new Map<string, TurbineTrendSeries[]>()
  for (const metric of shown.value) {
    const key = metric.axisGroup ?? metric.pointId
    groups.set(key, [...(groups.get(key) ?? []), metric])
  }
  const order = [...new Set(props.series.map(({ axisGroup, pointId }) => axisGroup ?? pointId))]
  return order.flatMap((id) => (groups.has(id) ? [groups.get(id)!] : []))
})
const rowHeight = 92
const chartHeight = computed(
  () => (props.omitTitle ? 5 : 32) + Math.max(1, rows.value.length) * rowHeight + 22,
)
const option = computed<EChartsOption>(() => {
  const base = baseChartOption()
  const text = baseAxisLabel()
  const grids = rows.value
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
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    ...(props.zoom && grids.length
      ? { dataZoom: [{ type: 'inside', filterMode: 'none', xAxisIndex: grids.map((_, i) => i) }] }
      : {}),
    grid: grids.map((_, i) => ({
      top: (props.omitTitle ? 15 : 35) + i * rowHeight,
      height: rowHeight - 23,
      left: 48,
      right: 16,
    })),
    xAxis: grids.map((_, i) => ({
      gridIndex: i,
      type: 'time',
      min: props.extent?.from,
      max: props.extent?.to,
      splitNumber: 3,
      axisPointer: { snap: true },
      axisLabel: {
        ...text,
        show: i === grids.length - 1,
        hideOverlap: true,
        formatter: day ? '{MM}-{dd} {HH}:{mm}' : '{HH}:{mm}:{ss}',
      },
      axisTick: { show: i === grids.length - 1 },
    })),
    yAxis: grids.map(([metric], i) => ({
      gridIndex: i,
      type: 'value',
      scale: true,
      name: metric?.unit,
      nameGap: 3,
      nameTextStyle: { ...text, color: seriesColor(metric!.axisGroup ?? metric!.pointId) },
      axisLine: {
        show: true,
        lineStyle: {
          color: verticalTrendStroke(seriesColor(metric!.axisGroup ?? metric!.pointId)),
        },
      },
      splitNumber: 2,
      axisLabel: { ...text, hideOverlap: true },
      splitLine: baseSplitLine(),
    })),
    series: grids.flatMap((items, i) =>
      items.map(({ pointId, unit, data, dashed }) => {
        const color = seriesColor(pointId)
        return {
          ...waveformLine,
          id: pointId,
          name: titleFor(pointId),
          xAxisIndex: i,
          yAxisIndex: i,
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
    ),
    ...(!grids.length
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
  <article class="stacked-turbine">
    <div class="stacked-legend" role="group" :aria-label="device + '图例'">
      <el-check-tag
        v-for="{ pointId } in series"
        :key="pointId"
        :checked="!hidden.includes(pointId)"
        @change="toggle(pointId)"
      >
        <span class="trend-key" :style="{ color: seriesColor(pointId) }" aria-hidden="true" />
        {{ titleFor(pointId) }}
      </el-check-tag>
    </div>
    <WorkbenchChart
      :option="option"
      :label="chartLabel ?? device + ' · 共享时间轴趋势'"
      :style="{ '--stacked-plot-height': chartHeight + 'px' }"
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
.stacked-turbine {
  border: 1px solid var(--app-border-soft);
  border-radius: var(--app-control-radius);
  min-width: 0;
  overflow: hidden;
}
.stacked-legend {
  display: flex;
  flex-wrap: wrap;
  gap: var(--app-space-1);
  padding: var(--app-space-2);
}
.stacked-legend .el-check-tag {
  font-size: var(--app-font-caption);
}
.trend-key {
  display: inline-block;
  inline-size: var(--app-space-2);
  margin-inline-end: var(--app-space-1);
  border-block-start: 2px solid currentColor;
  vertical-align: middle;
}
.stacked-turbine .workbench-chart {
  height: var(--stacked-plot-height);
}
</style>
