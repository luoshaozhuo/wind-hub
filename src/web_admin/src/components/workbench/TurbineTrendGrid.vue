<script setup lang="ts">
import { ref } from 'vue'
const columns = ref(2)
</script>

<template>
  <section class="turbine-trend-grid">
    <div class="turbine-trend-tools">
      <span class="app-caption">每行机组数</span>
      <el-segmented
        v-model="columns"
        size="small"
        aria-label="每行机组数"
        :options="[1, 2, 3, 4]"
      />
    </div>
    <div class="turbine-trend-layout" :data-columns="columns"><slot /></div>
  </section>
</template>

<style scoped>
.turbine-trend-grid {
  container-type: inline-size;
  min-width: 0;
}
.turbine-trend-tools {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: var(--app-space-2);
  margin-block-end: var(--app-space-2);
}
.turbine-trend-layout {
  display: grid;
  grid-template-columns: repeat(var(--columns, 1), minmax(0, 1fr));
  gap: var(--app-space-3);
  align-items: start;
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
