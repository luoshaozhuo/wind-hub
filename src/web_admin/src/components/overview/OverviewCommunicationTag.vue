<script setup lang="ts">
import { computed } from 'vue'
import { reachLabel, reachTone, type Reachability } from '../../domain/overview'

const props = defineProps<{ state: Reachability; qualified?: boolean }>()
const label = computed(
  () => (props.qualified && props.state !== 'not-checked' ? '通信' : '') + reachLabel[props.state],
)
</script>

<template>
  <el-tag
    class="app-status-tag"
    :class="'app-state-' + reachTone[state]"
    :type="reachTone[state]"
    size="small"
    effect="light"
    >{{ label }}</el-tag
  >
</template>
