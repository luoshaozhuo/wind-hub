<script setup lang="ts">
defineProps<{ title: string; description?: string }>()
</script>

<template>
  <div class="head workbench-page-head">
    <div>
      <h1>{{ title }}</h1>
      <p v-if="description" class="subtle">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="head-actions"><slot name="actions" /></div>
  </div>
</template>
