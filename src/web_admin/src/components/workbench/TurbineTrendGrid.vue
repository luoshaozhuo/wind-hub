<script setup lang="ts">
defineProps<{ columns: number; spacious?: boolean }>()
</script>

<template>
  <section class="turbine-trend-grid" :class="{ spacious }">
    <div class="turbine-trend-layout" :data-columns="columns"><slot /></div>
  </section>
</template>

<style scoped>
.turbine-trend-grid {
  container-type: inline-size;
  min-width: 0;
}
.turbine-trend-layout {
  display: grid;
  grid-template-columns: repeat(var(--columns, 1), minmax(0, 1fr));
  gap: var(--app-space-3);
  align-items: start;
}
.spacious .turbine-trend-layout {
  gap: var(--app-space-4);
}
@container (min-width: 31rem) {
  .turbine-trend-layout:not([data-columns='1']) {
    --columns: 2;
  }
}
@container (min-width: 46rem) {
  .turbine-trend-layout:is([data-columns='3'], [data-columns='4']) {
    --columns: 3;
  }
}
@container (min-width: 60rem) {
  .turbine-trend-layout[data-columns='4'] {
    --columns: 4;
  }
}
</style>
