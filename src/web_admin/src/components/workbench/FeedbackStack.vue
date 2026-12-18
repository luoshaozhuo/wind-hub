<script setup lang="ts">
import { computed, watch, onBeforeUnmount, ref } from 'vue'
import { useZIndex } from 'element-plus'
import { useViewport } from '../../composables/useViewport'
import { notices } from '../../composables/feedback'

const { isMobile } = useViewport()
const { nextZIndex } = useZIndex()
const layer = ref(0)
const paused = ref(false)
const focused = ref(false)
const expanded = ref(false)
const visible = computed(() =>
  notices.value.slice(0, expanded.value ? undefined : isMobile.value ? 1 : 3),
)
const timers = new Map<number, ReturnType<typeof setTimeout>>()
function close(id: number) {
  notices.value = notices.value.filter((item) => item.id !== id)
  if (!notices.value.length) expanded.value = false
}
function clear() {
  timers.forEach((timer) => clearTimeout(timer))
  timers.clear()
}
watch(
  () => notices.value.map((n) => n.id).join(','),
  () => {
    layer.value = nextZIndex()
  },
)
watch(
  [visible, paused, focused, expanded],
  () => {
    clear()
    if (paused.value || focused.value || expanded.value) return
    for (const n of visible.value)
      timers.set(
        n.id,
        setTimeout(() => close(n.id), ['warning', 'error'].includes(n.level) ? 5000 : 3000),
      )
  },
  { deep: true },
)
onBeforeUnmount(clear)
</script>
<template>
  <Teleport to="body">
    <section
      v-if="notices.length"
      class="feedback-stack"
      :style="{ zIndex: layer }"
      aria-label="操作反馈"
      @mouseenter="paused = true"
      @mouseleave="paused = false"
      @focusin="focused = true"
      @focusout="focused = false"
    >
      <el-alert
        v-for="item in visible"
        :key="item.id"
        :type="item.level"
        show-icon
        :closable="false"
      >
        <template #title
          >{{ item.text }} <span v-if="item.count > 1">× {{ item.count }}</span></template
        >
        <el-button text size="small" :aria-label="'关闭提醒 ' + item.text" @click="close(item.id)"
          >关闭</el-button
        >
      </el-alert>
      <el-button
        v-if="expanded || visible.length < notices.length"
        size="small"
        @click="expanded = !expanded"
        >{{ expanded ? '收起' : '全部提醒 (' + notices.length + ')' }}</el-button
      >
    </section>
  </Teleport>
</template>
<style scoped>
.feedback-stack {
  position: fixed;
  inset-block-start: calc(var(--app-header-height) + var(--app-space-2));
  left: 50%;
  transform: translateX(-50%);
  width: min(92vw, 30rem);
  max-height: 60dvh;
  overflow: auto;
  display: grid;
  gap: var(--app-space-2);
  pointer-events: none;
}
.feedback-stack > * {
  pointer-events: auto;
  box-shadow: var(--app-elevation-soft);
}
.feedback-stack :deep(.el-alert__content) {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--app-space-2);
  flex: 1;
  min-width: 0;
}
.feedback-stack :deep(.el-alert__description) {
  margin: 0;
}
</style>
