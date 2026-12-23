<script setup lang="ts">
import { computed } from 'vue'
import type { EChartsOption, BarSeriesOption } from 'echarts'
import type { Summary } from '../../api/evaluations'
import { metricName, timeBuckets, type Interval } from '../../domain/evaluationAnalysis'
import { baseChartOption } from '../../utils/chartTheme'
import WorkbenchChart from './WorkbenchChart.vue'
const props = defineProps<{ items: Summary[]; range: Interval; single?: boolean }>()
const emit = defineEmits<{ compare: [range: Interval]; analyze: [event: Summary] }>()
const selected = defineModel<string>({ default: '' })
const bins = computed(() => timeBuckets(props.items, props.range, []))
const seriesKey = (name: string, unit: string) => JSON.stringify([name, unit])
const choices = computed(() => {
  const map = new Map<string, string>()
  for (const r of props.items)
    for (const m of r.metrics)
      map.set(
        seriesKey(m.name, m.unit),
        metricName(m.name) + (m.unit && m.unit !== '1' ? ' · ' + m.unit : ''),
      )
  return [...map].map(([value, label]) => ({ value, label }))
})
const key = computed(
  () =>
    choices.value.find((c) => c.value === selected.value) ??
    choices.value.find((c) => c.label.startsWith('响应延迟')) ??
    choices.value[0],
)
const points = computed(() =>
  [...props.items].reverse().map((r) => ({
    row: r,
    m: r.metrics.find((m) => seriesKey(m.name, m.unit) === key.value?.value),
  })),
)
const stamp = (ms: number) => new Date(ms).toLocaleString('sv-SE').slice(5)
const option = computed<EChartsOption>(() => {
  const base = baseChartOption()
  const text = base.textStyle.color
  const unit = props.single
  const cols = bins.value
  const time = unit
    ? points.value.map((p) => stamp(Date.parse(p.row.window.start)))
    : cols.map((b) => stamp(b.start))
  const bars: BarSeriesOption[] = (['pass', 'incomplete', 'fail', 'other'] as const).map(
    (k, i) => ({
      type: 'bar',
      stack: 'count',
      barMaxWidth: 44,
      name: ['合格', '数据不足', '不合格', '其他'][i],
      itemStyle: { color: ['#21b597', '#eca344', '#ed6973', '#889bb5'][i] },
      data: cols.map((b) => (k === 'other' ? b.total - b.pass - b.fail - b.incomplete : b[k])),
    }),
  )
  return {
    ...base,
    tooltip: { ...base.tooltip, renderMode: 'richText', axisPointer: { type: 'shadow' } },
    legend: { top: 2, textStyle: { color: text } },
    grid: { left: 58, right: unit ? 26 : 55, top: 52, bottom: unit ? 64 : 38 },
    xAxis: {
      type: 'category',
      data: time,
      axisLabel: {
        color: text,
        hideOverlap: true,
        formatter: (s: string) =>
          props.range.end - props.range.start > 86400000
            ? s.slice(0, 11)
            : s.slice(6, unit ? 14 : 11),
      },
    },
    yAxis: [
      {
        type: 'value',
        scale: unit,
        name: unit ? '' : '事件数',
        minInterval: unit ? undefined : 1,
        axisLabel: { color: text },
        splitLine: { lineStyle: { opacity: 0.16 } },
      },
      ...(unit
        ? []
        : [
            {
              type: 'value' as const,
              min: 0,
              max: 100,
              axisLabel: { color: text, formatter: '{value}%' },
              splitLine: { show: false },
            },
          ]),
    ],
    dataZoom: unit ? [{ type: 'inside' }, { type: 'slider', height: 16, bottom: 5 }] : [],
    series: unit
      ? [
          {
            name: key.value?.label ?? '指标',
            type: 'line',
            symbol: 'circle',
            symbolSize: 9,
            connectNulls: false,
            data: points.value.map(({ row, m }) => ({
              value: m?.value ?? null,
              itemStyle: { color: row.effective_verdict === 'FAIL' ? '#ed6973' : base.color[0] },
            })),
          },
          {
            name: '记录阈值',
            type: 'line',
            lineStyle: { type: 'dashed' },
            symbol: 'none',
            data: points.value.map(({ m }) => m?.threshold ?? null),
          },
        ]
      : [
          ...bars,
          {
            name: '合格率',
            type: 'line',
            yAxisIndex: 1,
            symbol: 'circle',
            symbolSize: 8,
            lineStyle: { width: 2.5 },
            itemStyle: { color: base.color[0] },
            data: cols.map((b) => (b.rate === '—' ? null : parseFloat(b.rate))),
            tooltip: { valueFormatter: (v) => String(v) + '%' },
          },
        ],
  }
})
function choose(i: number) {
  if (props.single) {
    if (points.value[i]) emit('analyze', points.value[i].row)
  } else {
    const b = bins.value[i]
    if (b?.total) emit('compare', { start: b.start, end: b.end })
  }
}
</script>
<template>
  <section class="box">
    <div class="head">
      <strong>{{ single ? '单机指标趋势' : '事件量与合格率趋势' }}</strong>
      <small>{{
        single ? '显示所选规则全部判定，点击数据点分析事件' : '点击柱形或折线节点定位时段'
      }}</small>
      <el-select
        v-if="single && key"
        :model-value="key.value"
        size="small"
        style="width: 190px; margin-left: auto"
        aria-label="趋势指标"
        @update:model-value="selected = $event"
        ><el-option v-for="c in choices" :key="c.value" :value="c.value" :label="c.label"
      /></el-select>
    </div>
    <WorkbenchChart
      v-if="items.length && (!single || key)"
      :option="option"
      :label="single ? '单机指标趋势' : '事件量与合格率趋势'"
      style="height: clamp(240px, 30vh, 340px)"
      @datum="choose"
    />
    <el-empty v-else description="当前范围暂无趋势数据" :image-size="60" />
  </section>
</template>
<style scoped>
.head {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 9px;
}
small {
  color: var(--el-text-color-secondary);
}
</style>
