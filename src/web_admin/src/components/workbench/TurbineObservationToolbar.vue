<script setup lang="ts">
import type { TrendAxisMode } from '../../domain/trendAxisPolicy'
import type { TrendLaneHeight } from '../../utils/chartTheme'
import TurbinePlotOptions from './TurbinePlotOptions.vue'

defineProps<{ ratedAvailable?: boolean; fixedExpands?: boolean }>()
const columns = defineModel<number>('columns')
const laneHeight = defineModel<TrendLaneHeight>('laneHeight')
const mode = defineModel<TrendAxisMode>('mode', { required: true })
const shared = defineModel<boolean>('shared')
const overlays = defineModel<string[]>('overlays')
</script>

<template>
  <div
    class="observation-tools"
    :class="{ 'is-single': !$slots.scope }"
    aria-label="机组观测工具栏"
    role="group"
  >
    <slot name="scope" />
    <slot name="variables" />
    <TurbinePlotOptions
      v-model:columns="columns"
      v-model:lane-height="laneHeight"
      v-model:mode="mode"
      v-model:shared="shared"
      v-model:overlays="overlays"
      :with-shared="!!$slots.scope"
      :rated-available="ratedAvailable"
      :fixed-expands="fixedExpands"
    />
  </div>
</template>

<style scoped>
.observation-tools {
  display: grid;
  align-items: center;
  gap: var(--app-space-3);
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-md)), 1fr));
  margin-block-end: var(--app-space-3);
}
@container (min-width: 52rem) {
  .observation-tools {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr) max-content;
  }
}
.observation-tools.is-single {
  grid-template-columns: minmax(0, var(--app-field-width-lg)) max-content;
  margin-block-end: 0;
}
</style>
