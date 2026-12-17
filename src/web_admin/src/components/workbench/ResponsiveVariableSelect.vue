<script setup lang="ts" generic="T extends string">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { visibleTagCount } from '../../utils/visibleTagCount'

const props = withDefaults(
  defineProps<{
    options: readonly { id: T; label: string }[]
    label: string
    prefix?: string
    placeholder?: string
    disabled?: boolean
  }>(),
  { placeholder: '选择变量' },
)
const selected = defineModel<readonly T[]>({ required: true })
const root = ref<HTMLElement>()
const rail = ref<HTMLElement>()
const maxTags = ref(1)
const labels = computed(() =>
  selected.value.map((id) => props.options.find((point) => point.id === id)?.label ?? id),
)
let observer: ResizeObserver | undefined
function measure() {
  if (!root.value?.clientWidth || !rail.value) return
  const [prefix = 0, counter = 0, ...tags] = Array.from(rail.value.children).map(
    (element) => element.getBoundingClientRect().width,
  )
  // Leave room for the select's two paddings, chevron and gaps, and its filter input.
  maxTags.value = visibleTagCount(
    root.value.clientWidth - prefix - (props.prefix ? 60 : 54),
    tags,
    counter,
    6,
  )
}
onMounted(() => {
  measure()
  if (typeof ResizeObserver === 'function' && root.value && rail.value) {
    observer = new ResizeObserver(measure)
    observer.observe(root.value)
    observer.observe(rail.value)
  }
})
watch([labels, () => props.disabled, () => props.prefix], measure, { flush: 'post' })
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div ref="root" class="responsive-variable-select">
    <el-select
      v-model="selected"
      :aria-label="label"
      :placeholder="placeholder"
      multiple
      filterable
      collapse-tags
      collapse-tags-tooltip
      :max-collapse-tags="maxTags"
      :disabled="disabled"
    >
      <template v-if="prefix" #prefix
        ><span class="app-caption">{{ prefix }}</span></template
      >
      <el-option v-for="item in options" :key="item.id" :label="item.label" :value="item.id" />
    </el-select>
    <div class="tag-probe-clip" aria-hidden="true" inert>
      <div ref="rail" class="tag-probe">
        <span class="app-caption">{{ prefix }}</span>
        <el-tag type="info">+ {{ Math.max(1, labels.length - 1) }}</el-tag>
        <el-tag v-for="label in labels" :key="label" type="info" :closable="!disabled">{{
          label
        }}</el-tag>
      </div>
    </div>
  </div>
</template>

<style scoped>
.responsive-variable-select {
  min-inline-size: 0;
  position: relative;
}
.responsive-variable-select > .el-select {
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
