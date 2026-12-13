<script setup lang="ts">
import { unitSignals } from '../../domain/energyUnitSignals'
import type { EnergyUnitSignal } from '../../domain/energyUnitSignals'

const selected = defineModel<EnergyUnitSignal[]>({ required: true })
defineProps<{ label: string }>()
</script>

<template>
  <el-select
    v-model="selected"
    :aria-label="label"
    :placeholder="label"
    multiple
    filterable
    collapse-tags
    collapse-tags-tooltip
  >
    <el-option
      v-for="signal in unitSignals"
      :key="signal.key"
      :label="signal.label"
      :value="signal.key"
    />
  </el-select>
</template>
