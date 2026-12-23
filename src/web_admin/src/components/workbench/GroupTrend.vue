<script setup lang="ts">
import { computed, ref } from 'vue'
import type { EChartsOption } from 'echarts'
import type { Summary } from '../../api/evaluations'
import { timeBuckets, type Interval } from '../../domain/evaluationAnalysis'
import { baseChartOption } from '../../utils/chartTheme'
import WorkbenchChart from './WorkbenchChart.vue'
const props = defineProps<{ items: Summary[]; range: Interval; ids: string[] }>()
const emit = defineEmits<{ select: [id: string] }>()
const metric = ref('合格率')
const bins = computed(() => timeBuckets(props.items, props.range, props.ids))
const option = computed<EChartsOption>(() => {
  const base = baseChartOption()
  const percent = metric.value === '合格率'
  const long = props.range.end - props.range.start >= 12 * 86400000
  return {
    ...base,
    tooltip: { ...base.tooltip, order: 'valueDesc', renderMode: 'richText' },
    legend: { type: 'scroll', top: 4, textStyle: { color: base.textStyle.color } },
    grid: { left: 52, right: 26, top: 46, bottom: 30 },
    xAxis: {
      type: 'category',
      data: bins.value.map((b) =>
        new Date(b.start).toLocaleString('sv-SE').slice(5, long ? 10 : 16),
      ),
      axisLabel: { hideOverlap: true },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: percent ? 100 : undefined,
      minInterval: 1,
      axisLabel: { formatter: percent ? '{value}%' : '{value}' },
    },
    series: props.ids.map((name, i) => ({
      type: 'line' as const,
      name,
      symbolSize: 6,
      lineStyle: { type: i >= 10 ? ('dashed' as const) : ('solid' as const) },
      emphasis: { focus: 'series' as const },
      data: bins.value.map((b) => {
        const c = b.cells[i]
        if (!c.total) return null
        if (!percent) return metric.value === '不合格数' ? c.fail : c.incomplete
        return c.rate === '—' ? null : parseFloat(c.rate)
      }),
    })),
  }
})
</script>
<template>
  <section class="box">
    <div class="head">
      <strong>组内趋势对比</strong><small>本页设备 · 同一时段与规则 · 点击曲线进入单机</small>
      <el-radio-group v-model="metric" size="small" aria-label="组内对比指标">
        <el-radio-button v-for="m in ['合格率', '不合格数', '数据不足数']" :key="m" :value="m">{{
          m
        }}</el-radio-button>
      </el-radio-group>
    </div>
    <WorkbenchChart
      label="组内设备趋势对比"
      :option="option"
      style="height: 270px"
      @series-select="emit('select', $event)"
    />
  </section>
</template>
<style scoped>
.head {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
small {
  color: var(--el-text-color-secondary);
}
.el-radio-group {
  margin-left: auto;
}
</style>
