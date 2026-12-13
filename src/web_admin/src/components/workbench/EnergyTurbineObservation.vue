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
import TurbineColumnSelect from './TurbineColumnSelect.vue'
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
  cursor?: EnergyCursor
  fixed?: boolean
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
const overlays = useTrendPreference(
  () => props.preferenceScope + ':overlays',
  ['rated', 'maximum'] as const,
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
const axisRanges = computed(() =>
  energyUnitAxisRanges(
    props.frames,
    visible.value.filter((device) => device.communicating),
    signals.value,
  ),
)
const series = computed(() =>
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
                  data: props.frames.map(({ at, units }) => [at, units[id]?.[index] ?? null]),
                },
              ],
        ),
      ]),
  ),
)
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
    <div v-if="!fixed" class="observation-filters">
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
      <EnergyVariableSelect v-model="fleetSignals" label="观测变量" show-label />
      <el-select
        v-model="overlays"
        aria-label="额外选项"
        placeholder="额外选项"
        multiple
        collapse-tags
      >
        <el-option label="显示额定功率" value="rated" />
        <el-option label="显示窗口最大值" value="maximum" />
      </el-select>
      <div class="observation-columns">
        <span class="app-caption">每行机组数</span><TurbineColumnSelect v-model="columns" />
      </div>
    </div>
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
          :axis-ranges="axisRanges"
          :rated-kw="!fixed && overlays.includes('rated') ? d.ratedKw : undefined"
          :show-maximum="!fixed && overlays.includes('maximum')"
          :expanded="fixed"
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
.observation-filters {
  display: grid;
  gap: var(--app-space-3);
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-md)), 1fr));
  margin-bottom: var(--app-space-3);
}
.observation-columns {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--app-space-2);
  white-space: nowrap;
}
@container (min-width: 52rem) {
  .observation-filters {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr) minmax(0, 1fr) max-content;
  }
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
.observation-fixed :deep(.multi-axis-turbine) {
  border: 0;
}
.observation-fixed .observation-offline {
  height: var(--app-chart-height-lg);
}
</style>
