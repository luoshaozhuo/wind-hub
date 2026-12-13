<script setup lang="ts">
import { workbenchGroups, workbenchTurbines } from '../../domain/turbineScope'

defineProps<{ modelValue?: string; disabled?: boolean }>()
defineEmits<{ 'update:modelValue': [value: string] }>()
</script>

<template>
  <el-select
    aria-label="机组或分组"
    placeholder="选择机组或分组"
    filterable
    :disabled="disabled"
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <el-option label="全场机组" value="all" />
    <el-option-group label="机组">
      <el-option v-for="id in workbenchTurbines" :key="id" :label="id" :value="id" />
    </el-option-group>
    <el-option-group label="分组">
      <el-option
        v-for="{ id } in workbenchGroups"
        :key="id"
        :label="'分组 ' + id"
        :value="'group:' + id"
      />
    </el-option-group>
  </el-select>
</template>
