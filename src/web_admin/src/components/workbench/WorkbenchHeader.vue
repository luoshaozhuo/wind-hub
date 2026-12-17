<script setup lang="ts">
defineProps<{ title: string; description?: string; compact?: boolean }>()
</script>

<template>
  <header v-if="compact" class="admin-workbench-heading">
    <div class="admin-workbench-heading-copy">
      <h1 class="app-section-title">{{ title }}</h1>
      <p v-if="description" class="app-body">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="app-actions"><slot name="actions" /></div>
  </header>
  <div v-else class="head workbench-page-head">
    <div>
      <h1>{{ title }}</h1>
      <p v-if="description" class="subtle">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="head-actions"><slot name="actions" /></div>
  </div>
</template>
