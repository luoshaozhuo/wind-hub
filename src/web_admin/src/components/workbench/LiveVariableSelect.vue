<script setup lang="ts">
import { analysisPoints } from '../../domain/workbench'
import type { WavePoint } from '../../domain/waveRecording'
import ResponsiveVariableSelect from './ResponsiveVariableSelect.vue'

defineProps<{ disabled?: boolean }>()
const selected = defineModel<readonly WavePoint[]>({ required: true })
</script>

<template>
  <ResponsiveVariableSelect
    v-model="selected"
    :options="analysisPoints"
    label="实时变量"
    prefix="采集变量"
    :disabled="disabled"
  />
</template>
