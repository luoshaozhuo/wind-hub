<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { EChartsOption } from 'echarts'
import WorkbenchChart from './WorkbenchChart.vue'
import WorkbenchPanel from './WorkbenchPanel.vue'
import {
  baseAxisLabel,
  baseAxisLine,
  baseChartOption,
  baseSplitLine,
  waveformLine,
} from '../../utils/chartTheme'

type Device = {
  id: string
  group: string
  measuredKw: number
  measuredKvar: number
  nacelleWindSpeed: number
  communicating: boolean
}
const props = defineProps<{ devices: readonly Device[]; hours: 1 | 24 | 168; end: number }>()
const metrics = [
  { key: 'measuredKw', label: '有功', unit: 'kW' },
  { key: 'measuredKvar', label: '无功', unit: 'kvar' },
  { key: 'nacelleWindSpeed', label: '机舱风速', unit: 'm/s' },
] as const
type Metric = (typeof metrics)[number]['key']
const variables = ref<Metric[]>(metrics.map(({ key }) => key))
const selected = ref('all')
const groups = computed(() => [...new Set(props.devices.map(({ group }) => group))])
const visible = computed(() =>
  props.devices.filter(
    ({ id, group }) =>
      selected.value === 'all' ||
      selected.value === 'group:' + group ||
      selected.value === 'unit:' + id,
  ),
)
const observed = computed(() => metrics.filter(({ key }) => variables.value.includes(key)))
const times = computed(() =>
  Array.from({ length: 61 }, (_, i) => props.end - (60 - i) * props.hours * 60_000),
)
const cursor = ref<{ id: string; at: number; index: number }>()
function updateCursor(id: string, at?: number) {
  if (at !== undefined) {
    const index = times.value.indexOf(at)
    if (index >= 0 && (cursor.value?.id !== id || cursor.value.at !== at))
      cursor.value = { id, at, index }
  } else if (cursor.value?.id === id) {
    cursor.value = undefined
  }
}
watch([selected, observed, times], () => {
  cursor.value = undefined
})
const options = computed(() => {
  const base = baseChartOption()
  return Object.fromEntries(
    visible.value
      .filter((d) => d.communicating)
      .map((device) => {
        const unitIndex = props.devices.findIndex(({ id }) => id === device.id)
        const colors = observed.value.map((metric) => base.color[metrics.indexOf(metric)])
        const option: EChartsOption = {
          ...base,
          color: colors,
          legend: { top: 0, textStyle: base.textStyle },
          grid: {
            top: 54,
            bottom: 25,
            left: 44,
            right: observed.value.length === 3 ? 94 : observed.value.length === 2 ? 48 : 17,
          },
          xAxis: {
            type: 'time',
            min: times.value[0],
            max: props.end,
            splitNumber: 4,
            axisLabel: { ...baseAxisLabel(), hideOverlap: true },
            axisLine: baseAxisLine(),
            axisPointer: { snap: true },
          },
          yAxis: observed.value.map((metric, i) => ({
            type: 'value',
            name: metric.unit,
            position: i === 0 ? 'left' : 'right',
            offset: i === 2 ? 46 : 0,
            nameTextStyle: { ...baseAxisLabel(), color: colors[i] },
            axisLabel: { ...baseAxisLabel(), color: colors[i] },
            splitNumber: 3,
            splitLine: { ...baseSplitLine(), show: i === 0 },
            scale: true,
          })),
          series: observed.value.map((metric, i) => ({
            ...waveformLine,
            name: metric.label,
            yAxisIndex: i,
            showSymbol: false,
            data: times.value.map((at) => {
              const baseline = device[metric.key]
              const phase = unitIndex + metrics.indexOf(metric)
              const drift = Math.sin(at / 360_000 + phase) - Math.sin(props.end / 360_000 + phase)
              return [
                at,
                Number((baseline + Math.max(Math.abs(baseline) * 0.075, 0.15) * drift).toFixed(2)),
              ]
            }),
            tooltip: { valueFormatter: (value) => String(value) + ' ' + metric.unit },
          })),
        }
        return [device.id, option]
      }),
  )
})
</script>

<template>
  <WorkbenchPanel compact title="机组观测">
    <div class="observation-filters">
      <el-select v-model="selected" aria-label="观测机组范围" filterable>
        <el-option label="全场机组" value="all" />
        <el-option-group label="机组分组">
          <el-option
            v-for="group in groups"
            :key="group"
            :label="group"
            :value="'group:' + group"
          />
        </el-option-group>
        <el-option-group label="机组号">
          <el-option v-for="d in devices" :key="d.id" :label="d.id" :value="'unit:' + d.id" />
        </el-option-group>
      </el-select>
      <el-select
        v-model="variables"
        multiple
        collapse-tags
        collapse-tags-tooltip
        aria-label="观测变量"
        placeholder="选择观测变量"
      >
        <el-option
          v-for="metric in metrics"
          :key="metric.key"
          :label="metric.label"
          :value="metric.key"
        />
      </el-select>
    </div>
    <el-empty
      v-if="!observed.length || !visible.length"
      :description="observed.length ? '没有匹配机组' : '请选择观测变量'"
      :image-size="56"
    />
    <div v-else class="observation-cards">
      <el-card v-for="d in visible" :key="d.id" shadow="never">
        <div class="observation-card-heading">
          <h3 class="app-panel-title">{{ d.id }}</h3>
          <span class="app-caption">{{ d.group }}</span>
        </div>
        <WorkbenchChart
          v-if="d.communicating && options[d.id]"
          :option="options[d.id]!"
          :label="d.id + '机组观测'"
          link-time-cursor
          :time-cursor="
            cursor && { at: cursor.at, index: cursor.index, source: cursor.id === d.id }
          "
          @time-cursor="updateCursor(d.id, $event)"
        />
        <el-empty v-else description="通信中断，暂无有效观测值" :image-size="56" />
      </el-card>
    </div>
  </WorkbenchPanel>
</template>

<style scoped>
.observation-filters,
.observation-cards {
  display: grid;
  gap: var(--app-space-3);
}
.observation-filters {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-md)), 1fr));
  margin-bottom: var(--app-space-3);
}
.observation-cards {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 25rem), 1fr));
}
.observation-card-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--app-space-2);
}
.observation-card-heading h3 {
  margin: 0;
}
</style>
