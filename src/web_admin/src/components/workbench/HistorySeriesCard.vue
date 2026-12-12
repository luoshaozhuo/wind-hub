<script setup lang="ts">
import { computed } from 'vue'
import type { EChartsOption } from 'echarts'
import type { HistorySeries } from '../../domain/historyData'
import type { TimeRange } from '../../domain/sampleRange'
import { analysisPoints } from '../../domain/workbench'
import { waveformLine, workbenchWaveform } from '../../utils/chartTheme'
import WorkbenchChart from './WorkbenchChart.vue'

const props = defineProps<{ series: HistorySeries; extent: TimeRange | null; range?: TimeRange }>()
const name = computed(
  () => analysisPoints.find(({ id }) => id === props.series.pointId)?.label ?? props.series.pointId,
)
const option = computed<EChartsOption>(() => {
  const base = workbenchWaveform(props.series.unit, name.value)
  const domain = props.range ?? props.extent
  return {
    ...base,
    xAxis: {
      ...base.xAxis,
      ...(domain
        ? {
            min: domain.from === domain.to ? domain.from - 500 : domain.from,
            max: domain.from === domain.to ? domain.to + 500 : domain.to,
          }
        : {}),
    },
    series: [
      {
        ...waveformLine,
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
</script>

<template>
  <el-card shadow="never" class="history-series-card">
    <WorkbenchChart
      v-if="series.rows.length"
      class="history-series-plot"
      :option="option"
      :label="name + '时序预览 · ' + series.unit"
    />
    <el-empty v-else description="这段时间没有数据" :image-size="60" />
  </el-card>
</template>

<style scoped>
.history-series-card {
  --el-card-padding: var(--app-space-2);
}
.history-series-plot {
  height: var(--app-chart-height-sm);
}
</style>
