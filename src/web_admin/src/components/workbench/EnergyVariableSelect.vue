<script setup lang="ts">
import { unitSignals } from '../../domain/energyUnitSignals'
import type { EnergyUnitSignal } from '../../domain/energyUnitSignals'
import ResponsiveVariableSelect from './ResponsiveVariableSelect.vue'

const selected = defineModel<EnergyUnitSignal[]>({ required: true })
const options = unitSignals.map(({ key, label }) => ({ id: key, label }))
defineProps<{ label: string; showLabel?: boolean }>()
</script>

<template>
  <ResponsiveVariableSelect
    :model-value="selected"
    :options="options"
    :label="label"
    :prefix="showLabel ? label : undefined"
    :placeholder="showLabel ? undefined : label"
    @update:model-value="selected = [...$event]"
  />
</template>
