<script setup lang="ts">
import { ref, watch } from 'vue'
import { ArrowLeft } from '@element-plus/icons-vue'
const props = defineProps<{
  inline?: boolean
  title: string
  busy?: boolean
  mayClose?: () => Promise<boolean>
}>()
const opened = defineModel<boolean>({ required: true })
async function cancel() {
  if (!props.busy && (!props.mayClose || (await props.mayClose()))) opened.value = false
}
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
      <el-button text class="inline-editor-back" :disabled="busy" :icon="ArrowLeft" @click="cancel"
        >返回列表</el-button
      >
      <h2 ref="heading" class="app-panel-title" tabindex="-1">{{ title }}</h2>
    </header>
    <slot />
    <footer class="inline-editor-footer"><slot name="footer" /></footer>
  </section>
  <el-drawer
    v-else-if="!inline"
    v-model="opened"
    :before-close="cancel"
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
  max-width: 46rem;
  min-width: 0;
}
.inline-editor-header,
.inline-editor-footer {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--app-space-medium);
  padding: 0.75rem 0;
}
.inline-editor-header {
  padding-block: 0 0.75rem;
  border-bottom: var(--app-line-thin) var(--el-border-color-light);
  margin-bottom: 1rem;
}
.inline-editor-header h2 {
  margin: 0;
  font-weight: var(--app-font-weight-medium);
  min-width: 0;
}
.inline-editor-back {
  background: var(--el-fill-color-light);
  color: var(--el-text-color-primary);
  flex: none;
  min-height: 34px;
}
.inline-editor-back:not(:disabled):hover {
  color: var(--el-color-primary);
}
.inline-editor-header h2:focus {
  outline: none;
}
.inline-editor-footer {
  position: sticky;
  bottom: 0;
  z-index: 1;
  justify-content: flex-end;
  background: var(--el-bg-color);
  border-top: var(--app-line-thin) var(--el-border-color-light);
}
.inline-editor-footer :deep(.el-button + .el-button) {
  margin-left: 0;
}
</style>
