<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useTrendPreference } from '../../composables/useTrendPreference'
import { energyUnitAxisRanges } from '../../domain/energyAxisRange'
import type { TurbineTrendSeries } from '../../domain/turbineScope'
import WorkbenchPanel from './WorkbenchPanel.vue'
import TurbineTrendGrid from './TurbineTrendGrid.vue'
import TurbineMultiAxisTrend from './TurbineMultiAxisTrend.vue'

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
const legendItems = metrics.map(({ key, label }) => ({ id: key, label }))
const range = computed(() => {
  const from = props.frames[0]?.at
  const end = props.frames[props.frames.length - 1]?.at
  if (from === undefined || end === undefined) return null
  return { from, to: from === end ? end + 1000 : end }
})
const axisRanges = computed(() => {
  const bounds = energyUnitAxisRanges(
    props.frames,
    props.devices.map(({ id }) => id),
  )
  return Object.fromEntries(metrics.map(({ key }, i) => [key, bounds[i]!]))
})
const series = computed(() =>
  Object.fromEntries(
    visible.value
      .filter((device) => device.communicating)
      .map(({ id }) => [
        id,
        observed.value.map((metric): TurbineTrendSeries => ({
          pointId: metric.key,
          unit: metric.unit,
          data: props.frames.map(({ at, units }) => [
            at,
            units[id]?.[metrics.indexOf(metric)] ?? null,
          ]),
        })),
      ]),
  ),
)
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
        <TurbineMultiAxisTrend
          v-if="d.communicating && series[d.id]"
          :device="d.id"
          :preference="preferenceScope + ':legend'"
          :series="series[d.id]!"
          :legend-items="legendItems"
          :chart-label="d.id + '机组观测'"
          :extent="range"
          :axis-ranges="axisRanges"
          :expanded="fixed"
          :cursor="cursor && { at: cursor.at, source: cursor.id }"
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
}
.observation-offline {
  height: var(--app-chart-height-sm);
  border: 1px solid var(--app-border-soft);
  border-radius: var(--app-control-radius);
  display: grid;
  place-content: center;
  justify-items: center;
  gap: var(--app-space-2);
}
.observation-fixed .observation-card {
  border: 0;
}
.observation-fixed .observation-offline {
  height: var(--app-chart-height-lg);
}
</style>
