<script setup lang="ts">
withDefaults(defineProps<{ size?: 'small' | 'default' }>(), { size: 'small' })
const columns = defineModel<number>({ required: true })
</script>

<template>
  <el-segmented v-model="columns" :size="size" aria-label="每行机组数" :options="[1, 2, 3, 4]" />
</template>
