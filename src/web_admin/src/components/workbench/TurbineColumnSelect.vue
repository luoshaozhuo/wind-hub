<script setup lang="ts">
const columns = defineModel<number>({ required: true })
</script>

<template>
  <el-segmented v-model="columns" size="small" aria-label="每行机组数" :options="[1, 2, 3, 4]" />
</template>
