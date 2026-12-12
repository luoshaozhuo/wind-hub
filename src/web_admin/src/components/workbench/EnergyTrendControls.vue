<script setup lang="ts">
import EnergyRecordingControls from './EnergyRecordingControls.vue'
import type { EnergyMinutes } from '../../domain/energyTelemetry'
import type { useEnergyRecording } from '../../composables/useEnergyRecording'

const props = defineProps<{
  minutes: EnergyMinutes
  controls: ReturnType<typeof useEnergyRecording>
}>()
const emit = defineEmits<{ 'update:minutes': [value: EnergyMinutes] }>()
const ranges = [
  { label: '10 分钟', value: 10 },
  { label: '30 分钟', value: 30 },
  { label: '1 小时', value: 60 },
]
function selectTime(value: unknown) {
  if (value === 10 || value === 30 || value === 60) emit('update:minutes', value)
}
</script>

<template>
  <div class="energy-trend-tools">
    <el-segmented
      aria-label="趋势时间范围"
      size="small"
      :options="ranges"
      :model-value="minutes"
      :disabled="props.controls.recording.value || props.controls.reviewing.value"
      @change="selectTime"
    />
    <div class="energy-trend-operations"><EnergyRecordingControls :controls="controls" /></div>
  </div>
</template>

<style scoped>
.energy-trend-tools {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  min-width: 0;
  gap: var(--app-space-2) var(--app-space-3);
}
.energy-trend-operations {
  margin-inline-start: auto;
}
</style>
