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
  waveformLine,
  workbenchTrendLanes,
  workbenchLaneTooltip,
  workbenchTrendPalette,
  workbenchYGradient,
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
  expanded?: boolean
  axisRanges?: Readonly<Record<string, { min: number; max: number }>>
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
const palette = workbenchTrendPalette(Math.max(6, metrics.length))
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
const renderedAxes = computed(() =>
  axes.value.filter((axis) => visibleAxes.value.has(axisKey(axis))),
)
const chartTop = computed(() => (props.omitTitle ? 17 : 40))
const chartHeight = computed(
  () =>
    chartTop.value +
    24 +
    Math.max(1, axes.value.length) * (props.expanded || props.omitTitle ? 91 : 70),
)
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
          left: 'center',
          top: 3,
          textStyle: { ...base.textStyle, fontWeight: 'normal' },
        },
    tooltip: workbenchLaneTooltip(shown.value.map(({ unit }) => unit)),
    ...(props.zoom && axisCount
      ? {
          dataZoom: [
            { type: 'inside', filterMode: 'none', xAxisIndex: renderedAxes.value.map((_, i) => i) },
          ],
        }
      : {}),
    ...workbenchTrendLanes(
      renderedAxes.value.map((axis) => ({
        unit: axis.unit,
        color: seriesColor(axisKey(axis)),
        ...props.axisRanges?.[axisKey(axis)],
      })),
      {
        top: chartTop.value,
        height: chartHeight.value,
        from: props.extent?.from,
        to: props.extent?.to,
        format: day ? '{MM}-{dd} {HH}:{mm}' : '{HH}:{mm}',
      },
    ),
    visualMap: shown.value.map((metric, i) =>
      workbenchYGradient(
        i,
        seriesColor(metric.pointId),
        shown.value
          .filter((item) => axisKey(item) === axisKey(metric))
          .flatMap((item) => item.data),
        props.axisRanges?.[axisKey(metric)],
      ),
    ),
    series: shown.value.map((metric) => {
      const { pointId, unit, data, dashed } = metric
      const color = seriesColor(pointId)
      const axisIndex = renderedAxes.value.findIndex((axis) => axisKey(axis) === axisKey(metric))
      return {
        ...waveformLine,
        id: pointId,
        name: titleFor(pointId),
        xAxisIndex: axisIndex,
        yAxisIndex: axisIndex,
        itemStyle: { color },
        lineStyle: {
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
      :style="{ '--trend-lanes-height': chartHeight + 'px' }"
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
  height: var(--trend-lanes-height);
}
.trend-key.is-dashed {
  border-block-start-style: dashed;
}
</style>
