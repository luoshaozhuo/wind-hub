<script setup lang="ts">
defineProps<{ title: string; description?: string; compact?: boolean; hideHeader?: boolean }>()
</script>

<template>
  <el-card shadow="never" class="workbench-panel">
    <template v-if="!hideHeader" #header>
      <div class="workbench-panel-header">
        <div>
          <h2 :class="{ 'app-panel-title': compact }">
            <slot name="title">{{ title }}</slot>
          </h2>
          <p v-if="description" :class="compact ? 'app-caption' : 'subtle'">{{ description }}</p>
        </div>
        <div v-if="$slots.actions" class="workbench-actions"><slot name="actions" /></div>
      </div>
    </template>
    <slot />
  </el-card>
</template>

<style scoped>
.workbench-panel-header h2.app-panel-title {
  font-size: var(--app-font-panel-title);
}
</style>
