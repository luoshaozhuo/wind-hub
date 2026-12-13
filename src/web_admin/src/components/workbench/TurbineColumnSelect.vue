<script setup lang="ts">
withDefaults(defineProps<{ size?: 'small' | 'default'; label?: string }>(), {
  size: 'small',
  label: '每行机组数',
})
const columns = defineModel<number>({ required: true })
</script>

<template>
  <el-segmented v-model="columns" :size="size" :aria-label="label" :options="[1, 2, 3, 4]" />
</template>
