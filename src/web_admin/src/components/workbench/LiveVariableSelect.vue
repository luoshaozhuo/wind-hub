<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { analysisPoints } from '../../domain/workbench'
import type { WavePoint } from '../../domain/waveRecording'
import { visibleTagCount } from '../../utils/visibleTagCount'

const props = defineProps<{ disabled?: boolean }>()
const selected = defineModel<readonly WavePoint[]>({ required: true })
const root = ref<HTMLElement>()
const rail = ref<HTMLElement>()
const maxTags = ref(1)
const labels = computed(() =>
  selected.value.map((id) => analysisPoints.find((point) => point.id === id)?.label ?? id),
)
let observer: ResizeObserver | undefined
function measure() {
  if (!root.value?.clientWidth || !rail.value) return
  const [prefix = 0, counter = 0, ...tags] = Array.from(rail.value.children).map(
    (element) => element.getBoundingClientRect().width,
  )
  // Leave room for the select's two paddings, chevron and gaps, and its filter input.
  maxTags.value = visibleTagCount(root.value.clientWidth - prefix - 60, tags, counter, 6)
}
onMounted(() => {
  measure()
  if (typeof ResizeObserver === 'function' && root.value && rail.value) {
    observer = new ResizeObserver(measure)
    observer.observe(root.value)
    observer.observe(rail.value)
  }
})
watch([labels, () => props.disabled], measure, { flush: 'post' })
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div ref="root" class="live-variable-select">
    <el-select
      v-model="selected"
      aria-label="实时变量"
      placeholder="选择变量"
      multiple
      filterable
      collapse-tags
      collapse-tags-tooltip
      :max-collapse-tags="maxTags"
      :disabled="disabled"
    >
      <template #prefix><span class="app-caption">采集变量</span></template>
      <el-option
        v-for="item in analysisPoints"
        :key="item.id"
        :label="item.label"
        :value="item.id"
      />
    </el-select>
    <div class="tag-probe-clip" aria-hidden="true" inert>
      <div ref="rail" class="tag-probe">
        <span class="app-caption">采集变量</span>
        <el-tag type="info">+ {{ Math.max(1, labels.length - 1) }}</el-tag>
        <el-tag v-for="label in labels" :key="label" type="info" :closable="!disabled">{{
          label
        }}</el-tag>
      </div>
    </div>
  </div>
</template>

<style scoped>
.live-variable-select {
  min-inline-size: 0;
  position: relative;
}
.live-variable-select > .el-select {
  inline-size: 100%;
}
.tag-probe-clip {
  position: absolute;
  block-size: 0;
  inline-size: 0;
  overflow: hidden;
  visibility: hidden;
}
.tag-probe {
  display: inline-flex;
  inline-size: max-content;
  white-space: nowrap;
}
</style>
