<script setup lang="ts">
import { computed, useId } from 'vue'
import type { Field, Scalar } from '../../domain/energyParameterFlow'

const props = defineProps<{ spec: Field; value: Scalar | undefined; compact?: boolean }>()
const emit = defineEmits<{ update: [value: Scalar] }>()
const description = useId()
const numeric = computed(() => typeof props.spec.initial === 'number')
const hint = computed(() => {
  if (!numeric.value) return ''
  const s = props.spec
  return [
    s.min != null && s.max != null ? `${s.min} ～ ${s.max}${s.unit ? ' ' + s.unit : ''}` : s.unit,
    s.help,
  ]
    .filter(Boolean)
    .join(' · ')
})
</script>

<template>
  <div class="parameter-field" :class="{ 'is-compact': compact }">
    <span v-if="!compact" class="parameter-label"
      >{{ spec.label }}<small v-if="spec.unit">{{ spec.unit }}</small></span
    >
    <el-segmented
      v-if="spec.options && spec.algorithm && spec.options.length <= 4 && !compact"
      :model-value="String(value ?? '')"
      :options="spec.options.map(([value, label]) => ({ value, label }))"
      :aria-label="spec.label"
      @update:model-value="emit('update', String($event))"
    />
    <el-select
      v-else-if="spec.options"
      :model-value="String(value ?? '')"
      :aria-label="spec.label"
      @update:model-value="emit('update', String($event))"
    >
      <el-option v-for="[key, label] in spec.options" :key="key" :value="key" :label="label" />
    </el-select>
    <el-switch
      v-else-if="typeof spec.initial === 'boolean'"
      :model-value="Boolean(value)"
      :aria-label="spec.label"
      @update:model-value="emit('update', $event === true)"
    />
    <el-input-number
      v-else-if="numeric"
      :model-value="typeof value === 'number' && Number.isFinite(value) ? value : undefined"
      :controls="false"
      :step="spec.integer ? 1 : 0.01"
      :aria-label="spec.label"
      :aria-describedby="!compact && hint ? description : undefined"
      @update:model-value="emit('update', $event ?? NaN)"
    />
    <el-input
      v-else
      :model-value="String(value ?? '')"
      :aria-label="spec.label"
      @update:model-value="emit('update', $event)"
    />
    <small v-if="hint && !compact" :id="description" class="app-caption">{{ hint }}</small>
  </div>
</template>

<style scoped>
.parameter-field {
  display: grid;
  align-content: start;
  gap: var(--app-space-1);
  min-width: 0;
}
.parameter-field .el-select,
.parameter-field .el-input-number,
.parameter-field .el-segmented {
  width: 100%;
  min-width: 0;
}
.parameter-label {
  font-weight: var(--app-font-weight-medium);
  color: var(--el-text-color-primary);
}
.parameter-label small {
  margin-inline-start: var(--app-space-2);
  font-size: var(--app-font-caption);
  font-weight: var(--app-font-weight-regular);
  color: var(--el-text-color-secondary);
}
</style>
