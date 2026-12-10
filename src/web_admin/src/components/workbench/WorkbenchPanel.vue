<script setup lang="ts">
defineProps<{ title: string; description?: string }>()
</script>

<template>
  <el-card shadow="never" class="workbench-panel">
    <template #header>
      <div class="workbench-panel-header">
        <div>
          <h2>{{ title }}</h2>
          <p v-if="description" class="subtle">{{ description }}</p>
        </div>
        <div v-if="$slots.actions" class="workbench-actions"><slot name="actions" /></div>
      </div>
    </template>
    <slot />
  </el-card>
</template>
