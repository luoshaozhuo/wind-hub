<script setup lang="ts">
import { ref, watch } from 'vue'
import { ArrowLeft } from '@element-plus/icons-vue'
const props = defineProps<{ inline?: boolean; title: string; busy?: boolean }>()
const opened = defineModel<boolean>({ required: true })
const heading = ref<HTMLElement>()
watch(
  opened,
  (value) => {
    if (value && props.inline) heading.value?.focus({ preventScroll: true })
  },
  { flush: 'post', immediate: true },
)
</script>

<template>
  <section v-if="inline && opened" class="inline-editor" :aria-label="title">
    <header class="inline-editor-header">
      <h2 ref="heading" class="app-panel-title" tabindex="-1">{{ title }}</h2>
      <el-button link :disabled="busy" :icon="ArrowLeft" @click="opened = false"
        >返回列表</el-button
      >
    </header>
    <slot />
    <footer class="inline-editor-footer"><slot name="footer" /></footer>
  </section>
  <el-drawer
    v-else-if="!inline"
    v-model="opened"
    append-to-body
    :title="title"
    size="min(680px, 100vw)"
    :close-on-click-modal="false"
    :close-on-press-escape="!busy"
    :show-close="!busy"
  >
    <slot />
    <template #footer><slot name="footer" /></template>
  </el-drawer>
</template>

<style scoped>
.inline-editor {
  max-width: 42rem;
  border: 1px solid var(--el-border-color);
  border-radius: var(--app-panel-radius);
  background: var(--el-bg-color);
  overflow: hidden;
  padding: 0 1rem;
}
.inline-editor-header,
.inline-editor-footer {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding: 0.75rem 0;
}
.inline-editor-header {
  border-bottom: 1px solid var(--el-border-color-light);
  margin-bottom: 1rem;
}
.inline-editor-header h2 {
  margin: 0;
}
.inline-editor-header h2:focus {
  outline: none;
}
.inline-editor-footer {
  justify-content: flex-end;
  border-top: 1px solid var(--el-border-color-light);
}
.inline-editor-footer :deep(.el-button + .el-button) {
  margin-left: 0;
}
</style>
