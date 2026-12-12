<script setup lang="ts">
import { computed, ref } from 'vue'
import type { EChartsOption } from 'echarts'
import type { HistorySeries } from '../../domain/historyData'
import type { TimeRange, ZoomSelection } from '../../domain/sampleRange'
import { analysisPoints } from '../../domain/workbench'
import { workbenchRangeColors, workbenchTimeSeries } from '../../utils/chartTheme'
import WorkbenchChart from './WorkbenchChart.vue'
import WorkbenchPanel from './WorkbenchPanel.vue'

const props = defineProps<{
  series: HistorySeries
  extent: TimeRange | null
  range?: TimeRange
  controls?: boolean
}>()
const emit = defineEmits<{ zoomRange: [selection: ZoomSelection] }>()
const chartView = ref<InstanceType<typeof WorkbenchChart>>()
const rangeSliderId = 'history-time-selection'
const name = computed(
  () => analysisPoints.find(({ id }) => id === props.series.pointId)?.label ?? props.series.pointId,
)
const canZoom = computed(
  () => !!props.controls && !!props.extent && props.extent.to > props.extent.from,
)
const option = computed<EChartsOption>(() => {
  const base = workbenchTimeSeries(props.series.unit)
  const domain = props.controls ? props.extent : (props.range ?? props.extent)
  return {
    ...base,
    grid: { ...base.grid, top: 22, bottom: canZoom.value ? 68 : 22 },
    xAxis: {
      ...base.xAxis,
      ...(domain && domain.to > domain.from ? { min: domain.from, max: domain.to } : {}),
    },
    ...(canZoom.value
      ? {
          dataZoom: [
            {
              type: 'slider',
              id: rangeSliderId,
              xAxisIndex: 0,
              start: 0,
              end: 100,
              height: 28,
              bottom: 15,
              filterMode: 'none',
              brushSelect: false,
              ...workbenchRangeColors(),
            },
          ],
        }
      : {}),
    series: [
      {
        type: 'line',
        name: name.value,
        showSymbol: props.series.rows.length <= 1,
        data: props.series.rows.map((row) => [
          Date.parse(row.time),
          typeof row.value === 'number' ? row.value : null,
        ]),
      },
    ],
  }
})
defineExpose({ resetZoom: () => chartView.value?.resetZoom() })
</script>

<template>
  <WorkbenchPanel compact :title="name + '（' + series.unit + '）'">
    <WorkbenchChart
      v-if="series.rows.length"
      ref="chartView"
      :option="option"
      :range-slider-id="canZoom ? rangeSliderId : undefined"
      :label="name + (canZoom ? '时序预览和时间范围滑块' : '时序预览')"
      @zoom-range="emit('zoomRange', $event)"
    />
    <el-empty v-else description="这段时间没有数据" :image-size="60" />
  </WorkbenchPanel>
</template>
