<script setup lang="ts">
import { computed } from 'vue'
import type { EChartsOption } from 'echarts'
import type { AnalysisResult } from '../../domain/exploration'
import WorkbenchChart from './WorkbenchChart.vue'
import { baseChartOption, baseAxisLabel, baseSplitLine } from '../../utils/chartTheme'
const props = defineProps<{ result: AnalysisResult; label: string; resizable?: boolean }>()
const chart = computed<EChartsOption>(() => {
  const value = props.result
  if (!value) return {}
  const h = value.heat
  const base: EChartsOption = {
    ...baseChartOption(),
    animation: false,
    tooltip: { trigger: 'item' },
    grid: { left: 14, right: 25, top: 48, bottom: h ? 82 : 50, containLabel: true },
    xAxis: {
      type: h ? 'category' : 'value',
      name: value.x,
      nameLocation: 'middle',
      nameGap: 32,
      data: h?.x,
      scale: true,
      axisLabel: baseAxisLabel(),
    },
    yAxis: {
      type: h ? 'category' : 'value',
      name: value.y,
      splitLine: baseSplitLine(),
      data: h?.y.map((v) => Number(v.toFixed(3))),
      scale: true,
      axisLabel: baseAxisLabel(),
    },
  }
  if (h)
    return {
      ...base,
      visualMap: {
        min: 0,
        max: Math.max(...h.points.map((p) => p[2]), 1),
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
      },
      series: [{ name: '相对谱幅', type: 'heatmap', data: h.points }],
    }
  return {
    ...base,
    legend: value.series.length > 1 ? { top: 0 } : undefined,
    series: value.series.map((s) => ({
      name: s.name,
      type: s.kind ?? 'line',
      data: s.data,
      symbolSize: 7,
      showSymbol: false,
    })),
  }
})
</script>
<template>
  <div class="workbench-stack">
    <el-descriptions v-if="result.metrics.length" border :column="2" size="small">
      <el-descriptions-item v-for="[key, value] in result.metrics" :key="key" :label="key">{{
        value
      }}</el-descriptions-item>
    </el-descriptions>
    <WorkbenchChart :option="chart" :label="label" :class="{ 'analysis-resize': resizable }" />
    <p class="app-caption">{{ result.caption }}</p>
  </div>
</template>
<style scoped>
.analysis-resize {
  resize: vertical;
  overflow: hidden;
  min-height: var(--app-chart-height-sm);
  max-height: 80vh;
}
</style>
