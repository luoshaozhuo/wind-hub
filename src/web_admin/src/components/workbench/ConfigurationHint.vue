<script setup lang="ts">
import { destinations, type Destination } from '../../domain/configurationGuide'
defineProps<{ message: string; to: Destination; local?: boolean }>()
</script>
<template>
  <div class="configuration-hint" role="status">
    <span>{{ message }}</span>
    <a v-if="!local" :href="'#/admin/' + destinations[to][1]">前往 {{ destinations[to][0] }}</a
    ><slot />
  </div>
</template>
<style scoped>
.configuration-hint {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  padding: var(--app-space-2);
  font-size: var(--app-font-body);
  background: var(--app-bg-subtle);
  border-radius: var(--app-panel-radius);
  overflow-wrap: anywhere;
}
a {
  color: var(--el-color-primary);
  text-decoration: underline;
  text-underline-offset: 3px;
}
</style>
