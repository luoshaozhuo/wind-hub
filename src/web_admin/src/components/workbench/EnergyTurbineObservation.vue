<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  defaultFleetSignals,
  energyUnitSignalKeys,
  unitSignals,
} from '../../domain/energyUnitSignals'
import { useTrendPreference } from '../../composables/useTrendPreference'
import type { EnergyUnitSignal } from '../../domain/energyUnitSignals'
import EnergyVariableSelect from './EnergyVariableSelect.vue'
import TurbineObservationToolbar from './TurbineObservationToolbar.vue'
import { applyTrendAxisPolicy, trendAxisExtents } from '../../domain/trendAxisPolicy'
import type { TrendLaneHeight } from '../../utils/chartTheme'
import type { TrendAxisMode } from '../../domain/trendAxisPolicy'
import { energyUnitAxisRanges } from '../../domain/energyAxisRange'
import type { TurbineTrendSeries } from '../../domain/turbineScope'
import WorkbenchPanel from './WorkbenchPanel.vue'
import TurbineTrendGrid from './TurbineTrendGrid.vue'
import TurbineMultiAxisTrend from './TurbineMultiAxisTrend.vue'

import type { EnergyCursor, EnergyFrame } from '../../domain/energyTelemetry'

type Device = {
  id: string
  group: string
  ratedKw?: number
  communicating: boolean
}
const props = defineProps<{
  devices: readonly Device[]
  frames: readonly EnergyFrame[]
  scaleFrames?: readonly EnergyFrame[]
  cursor?: EnergyCursor
  fixed?: boolean
  singleAxisMode?: TrendAxisMode
  variables?: readonly EnergyUnitSignal[]
  preferenceScope: string
}>()
const emit = defineEmits<{ timeCursor: [id: string, at?: number]; clearCursor: [] }>()
const fleetSignals = useTrendPreference(
  () => props.preferenceScope + ':variables',
  energyUnitSignalKeys,
  defaultFleetSignals,
)
const columns = ref(2)
const laneHeight = ref<TrendLaneHeight>('standard')
const mode = ref<TrendAxisMode>('fixed')
const shared = ref(true)
const overlays = useTrendPreference(
  () => props.preferenceScope + ':overlays',
  ['rated', 'maximum'],
  [],
)
const signals = computed(() => props.variables ?? fleetSignals.value)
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
watch(selected, () => emit('clearCursor'))
const legendItems = unitSignals.map(({ key, label }) => ({ id: key, label }))
const range = computed(() => {
  const from = props.frames[0]?.at
  const end = props.frames[props.frames.length - 1]?.at
  if (from === undefined || end === undefined) return null
  return { from, to: from === end ? end + 1000 : end }
})
const toSeries = (frames: readonly EnergyFrame[]) =>
  Object.fromEntries(
    visible.value
      .filter((device) => device.communicating)
      .map(({ id }) => [
        id,
        unitSignals.flatMap((metric, index): TurbineTrendSeries[] =>
          !signals.value.includes(metric.key)
            ? []
            : [
                {
                  pointId: metric.key,
                  unit: metric.unit,
                  ...('axisGroup' in metric ? { axisGroup: metric.axisGroup } : {}),
                  ...('dashed' in metric ? { dashed: metric.dashed } : {}),
                  data: frames.map(({ at, units }) => [at, units[id]?.[index] ?? null]),
                },
              ],
        ),
      ]),
  )
const series = computed(() => toSeries(props.frames))
const axisRanges = computed(() => {
  const online = visible.value.filter((device) => device.communicating)
  if (props.fixed && props.singleAxisMode === 'fixed') {
    return Object.fromEntries(
      online.map((device) => [
        device.id,
        energyUnitAxisRanges(props.scaleFrames ?? props.frames, [device], signals.value),
      ]),
    )
  }
  // Use each machine's own rating for its preset before comparing to other machines.
  const presets = Object.fromEntries(
    online.map((device) => {
      const built = energyUnitAxisRanges([], [device], signals.value)
      if (built.measuredKvar) built.measuredKvar.min = -built.measuredKvar.max
      if (built.yaw) built.yaw = { min: -180, max: 180 }
      if (built.frequency) built.frequency = { min: 45, max: 55 }
      return [device.id, built]
    }),
  )
  const policy = props.fixed ? (props.singleAxisMode ?? 'adaptive') : mode.value
  if (policy === 'fixed') return applyTrendAxisPolicy({}, presets, policy, shared.value)
  const source =
    props.scaleFrames === undefined || props.scaleFrames.length === props.frames.length
      ? series.value
      : toSeries(props.scaleFrames)
  return applyTrendAxisPolicy(
    trendAxisExtents(
      online.map(({ id }) => ({ id, series: source[id] ?? [] })),
      range.value,
    ),
    presets,
    policy,
    !props.fixed && shared.value,
  )
})
</script>

<template>
  <component
    :is="fixed ? 'section' : WorkbenchPanel"
    v-bind="
      fixed ? { 'aria-label': '机组观测' } : { compact: true, title: '机组观测', hideHeader: true }
    "
    class="observation-section"
  >
    <slot name="actions" />
    <TurbineObservationToolbar
      v-if="!fixed"
      v-model:columns="columns"
      v-model:mode="mode"
      v-model:lane-height="laneHeight"
      v-model:shared="shared"
      v-model:overlays="overlays"
      rated-available
    >
      <template #scope>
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
      </template>
      <template #variables>
        <EnergyVariableSelect v-model="fleetSignals" label="观测变量" show-label />
      </template>
    </TurbineObservationToolbar>
    <el-empty v-if="!visible.length" description="没有匹配机组" :image-size="56" />
    <component
      v-else-if="signals.length"
      :is="fixed ? 'div' : TurbineTrendGrid"
      v-bind="fixed ? {} : { columns }"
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
          :axis-ranges="axisRanges[d.id]"
          :lane-height="fixed ? undefined : laneHeight"
          :rated-kw="!fixed && overlays.includes('rated') ? d.ratedKw : undefined"
          :show-maximum="!fixed && overlays.includes('maximum')"
          :omit-title="fixed"
          :cursor="cursor && { at: cursor.at, source: cursor.id }"
          @time-cursor="emit('timeCursor', d.id, $event)"
        />
        <div v-else class="observation-offline">
          <span class="app-panel-title">{{ d.id }}</span>
          <span class="app-caption">通信中断，暂无有效观测值</span>
        </div>
      </div>
    </component>
    <el-empty v-else description="请选择观测变量" :image-size="56" />
  </component>
</template>

<style scoped>
.observation-section {
  container-type: inline-size;
  min-width: 0;
}
.observation-card {
  min-width: 0;
}
.observation-offline {
  height: var(--app-chart-height-sm);
  border: var(--app-line-thin) var(--app-border-soft);
  border-radius: var(--app-control-radius);
  display: grid;
  place-content: center;
  justify-items: center;
  gap: var(--app-space-2);
}
.observation-fixed :deep(.multi-axis-turbine) {
  border: 0;
}
.observation-fixed .observation-offline {
  height: var(--app-chart-height-lg);
}
</style>
