<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { EChartsOption } from 'echarts'
import { useTrendPreference } from '../../composables/useTrendPreference'
import WorkbenchChart from './WorkbenchChart.vue'
import { energyUnitAxisRanges } from '../../domain/energyAxisRange'
import WorkbenchPanel from './WorkbenchPanel.vue'
import TurbineTrendGrid from './TurbineTrendGrid.vue'
import {
  baseAxisLabel,
  baseAxisLine,
  baseChartOption,
  baseSplitLine,
  verticalTrendStroke,
  waveformLine,
  waveformTrendStroke,
  workbenchTrendPalette,
  workbenchTrendLegend,
} from '../../utils/chartTheme'

import type { EnergyCursor, EnergyFrame } from '../../domain/energyTelemetry'

type Device = {
  id: string
  group: string
  communicating: boolean
}
const props = defineProps<{
  devices: readonly Device[]
  frames: readonly EnergyFrame[]
  cursor?: EnergyCursor
  fixed?: boolean
  preferenceScope: string
}>()
const emit = defineEmits<{ timeCursor: [id: string, at?: number]; clearCursor: [] }>()
const metrics = [
  { key: 'measuredKw', label: '有功', unit: 'kW' },
  { key: 'measuredKvar', label: '无功', unit: 'kvar' },
  { key: 'nacelleWindSpeed', label: '机舱风速', unit: 'm/s' },
] as const
const variables = useTrendPreference(
  () => props.preferenceScope,
  metrics.map(({ key }) => key),
)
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
watch([selected, observed], () => emit('clearCursor'))
const options = computed(() => {
  const base = baseChartOption()
  const palette = workbenchTrendPalette()
  const compact = !props.fixed
  const bounds = energyUnitAxisRanges(
    props.frames,
    props.devices.map(({ id }) => id),
  )
  const text = baseAxisLabel()
  return Object.fromEntries(
    visible.value
      .filter((d) => d.communicating)
      .map((device) => {
        const colors = observed.value.map((metric) => palette[metrics.indexOf(metric)]!)
        const option: EChartsOption = {
          ...base,
          color: colors,
          title: {
            text: device.id,
            left: 'center',
            top: 2,
            textStyle: { ...base.textStyle, fontWeight: 'normal' },
          },
          legend: compact ? { show: false } : workbenchTrendLegend(base.textStyle),

          grid: {
            top: compact ? 40 : 68,
            bottom: 25,
            left: compact ? 33 : 44,
            right:
              observed.value.length === 3
                ? compact
                  ? 67
                  : 94
                : observed.value.length === 2
                  ? compact
                    ? 38
                    : 48
                  : 17,
          },
          xAxis: {
            type: 'time',
            min: props.frames[0]?.at,
            max:
              props.frames.length === 1
                ? props.frames[0]!.at + 1000
                : props.frames[props.frames.length - 1]?.at,
            splitNumber: compact ? 2 : 4,
            axisLabel: {
              ...text,
              hideOverlap: true,
              formatter: compact ? '{HH}:{mm}' : '{HH}:{mm}:{ss}',
            },
            axisLine: baseAxisLine(),
            axisPointer: { snap: true },
          },
          yAxis: observed.value.map((metric, i) => ({
            type: 'value',
            name: metric.unit,
            position: i === 0 ? 'left' : 'right',
            offset: i === 2 ? (compact ? 32 : 46) : 0,
            ...bounds[metrics.indexOf(metric)],
            axisLine: { show: true, lineStyle: { color: verticalTrendStroke(colors[i]!) } },
            nameTextStyle: { ...baseAxisLabel(), color: colors[i] },
            axisLabel: {
              ...text,
              color: colors[i],
              hideOverlap: true,
              formatter: compact
                ? (value: number) => (Math.abs(value) >= 1000 ? value / 1000 + 'k' : String(value))
                : undefined,
            },
            splitNumber: 3,
            splitLine: { ...baseSplitLine(), show: i === 0 },
            scale: true,
          })),
          series: observed.value.map((metric, i) => {
            const data = props.frames.map(({ at, units }) => [
              at,
              units[device.id]?.[metrics.indexOf(metric)] ?? null,
            ])
            return {
              ...waveformLine,
              name: metric.label,
              yAxisIndex: i,
              itemStyle: { color: colors[i] },
              lineStyle: {
                ...waveformLine.lineStyle,
                color: waveformTrendStroke(colors[i]!, data),
              },
              showSymbol: false,
              data,
              tooltip: { valueFormatter: (value) => String(value) + ' ' + metric.unit },
            }
          }),
        }
        return [device.id, option]
      }),
  )
})
</script>

<template>
  <component
    :is="fixed ? 'section' : WorkbenchPanel"
    v-bind="fixed ? { 'aria-label': '机组观测' } : { compact: true, title: '机组观测' }"
    class="observation-section"
  >
    <slot name="actions" />
    <div class="observation-filters">
      <el-select v-if="!fixed" v-model="selected" aria-label="观测机组范围" filterable>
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
    <component
      v-else
      :is="fixed ? 'div' : TurbineTrendGrid"
      :class="{ 'observation-fixed': fixed }"
    >
      <div v-for="d in visible" :key="d.id" class="observation-card">
        <WorkbenchChart
          v-if="d.communicating && options[d.id]"
          :option="options[d.id]!"
          :label="d.id + '机组观测'"
          :last-sample="frames[frames.length - 1]?.at"
          :structure-key="variables.join(',')"
          merge-live
          link-time-cursor
          :time-cursor="
            cursor && { at: cursor.at, index: cursor.index, source: cursor.id === d.id }
          "
          @time-cursor="emit('timeCursor', d.id, $event)"
        />
        <div v-else class="observation-offline">
          <span class="app-panel-title">{{ d.id }}</span>
          <span class="app-caption">通信中断，暂无有效观测值</span>
        </div>
      </div>
    </component>
  </component>
</template>

<style scoped>
.observation-filters {
  display: grid;
  gap: var(--app-space-3);
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-md)), 1fr));
  margin-bottom: var(--app-space-3);
}
.observation-section {
  container-type: inline-size;
  min-width: 0;
}
.observation-card {
  min-width: 0;
  border: 1px solid var(--app-border-soft);
  border-radius: var(--app-control-radius);
}
.observation-card .workbench-chart,
.observation-offline {
  height: var(--app-chart-height-sm);
}
.observation-offline {
  display: grid;
  place-content: center;
  justify-items: center;
  gap: var(--app-space-2);
}
.observation-fixed .observation-card {
  border: 0;
}
.observation-fixed .workbench-chart,
.observation-fixed .observation-offline {
  height: var(--app-chart-height-lg);
}
</style>
