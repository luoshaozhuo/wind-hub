<script setup lang="ts">
import { computed } from 'vue'
import type { EChartsOption } from 'echarts'
import { useTrendPreference } from '../../composables/useTrendPreference'
import { analysisPoints } from '../../domain/workbench'
import type { TurbineTrendSeries } from '../../domain/turbineScope'
import type { TimeRange } from '../../domain/sampleRange'
import { baseAxisLabel, baseChartOption, baseSplitLine, waveformLine } from '../../utils/chartTheme'
import WorkbenchChart from './WorkbenchChart.vue'

const props = defineProps<{
  device: string
  preference: string
  series: readonly TurbineTrendSeries[]
  extent?: TimeRange | null
  zoom?: boolean
  cursor?: { at: number; source: string }
}>()
defineEmits<{ timeCursor: [at?: number] }>()
const hidden = useTrendPreference<string>(
  () => JSON.stringify([props.preference, props.device]),
  analysisPoints.map(({ id }) => id),
  [],
)
const shown = computed(() => props.series.filter(({ pointId }) => !hidden.value.includes(pointId)))
const titleFor = (pointId: string) =>
  analysisPoints.find(({ id }) => id === pointId)?.label ?? pointId
function toggle(point: string) {
  hidden.value = hidden.value.includes(point)
    ? hidden.value.filter((id) => id !== point)
    : [...hidden.value, point]
}
const rowHeight = 92
const chartHeight = computed(() => 32 + Math.max(1, shown.value.length) * rowHeight + 22)
const option = computed<EChartsOption>(() => {
  const base = baseChartOption()
  const text = baseAxisLabel()
  const rows = shown.value
  return {
    ...base,
    title: {
      text: props.device,
      left: 'center',
      top: 3,
      textStyle: { ...base.textStyle, fontWeight: 'normal' },
    },
    tooltip: { ...base.tooltip, trigger: 'axis', confine: true, axisPointer: { type: 'line' } },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    ...(props.zoom && rows.length
      ? { dataZoom: [{ type: 'inside', filterMode: 'none', xAxisIndex: rows.map((_, i) => i) }] }
      : {}),
    grid: rows.map((_, i) => ({
      top: 35 + i * rowHeight,
      height: rowHeight - 23,
      left: 48,
      right: 16,
    })),
    xAxis: rows.map((_, i) => ({
      gridIndex: i,
      type: 'time',
      min: props.extent?.from,
      max: props.extent?.to,
      splitNumber: 3,
      axisPointer: { snap: true },
      axisLabel: {
        ...text,
        show: i === rows.length - 1,
        hideOverlap: true,
        formatter: '{HH}:{mm}:{ss}',
      },
      axisTick: { show: i === rows.length - 1 },
    })),
    yAxis: rows.map(({ unit }, i) => ({
      gridIndex: i,
      type: 'value',
      scale: true,
      name: unit,
      nameGap: 3,
      nameTextStyle: text,
      splitNumber: 2,
      axisLabel: { ...text, hideOverlap: true },
      splitLine: baseSplitLine(),
    })),
    series: rows.map(({ pointId, unit, data }, i) => ({
      ...waveformLine,
      id: pointId,
      name: titleFor(pointId),
      xAxisIndex: i,
      yAxisIndex: i,
      itemStyle: { color: base.color[analysisPoints.findIndex(({ id }) => id === pointId)] },
      showSymbol: data.length === 1,
      data: [...data],
      tooltip: { valueFormatter: (v) => (typeof v === 'number' ? v + ' ' + unit : '—') },
    })),
    ...(!rows.length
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
        {{ titleFor(pointId) }}
      </el-check-tag>
    </div>
    <WorkbenchChart
      :option="option"
      :label="device + ' · 共享时间轴趋势'"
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
.stacked-turbine .workbench-chart {
  height: var(--stacked-plot-height);
}
</style>
