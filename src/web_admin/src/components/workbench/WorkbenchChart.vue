<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'

const props = defineProps<{ option: EChartsOption; label: string }>()
const container = ref<HTMLElement>()
let instance: echarts.ECharts | undefined
let observer: ResizeObserver | undefined

onMounted(() => {
  if (!container.value) return
  instance = echarts.init(container.value)
  instance.setOption(props.option)
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(() => instance?.resize())
    observer.observe(container.value)
  }
})
watch(
  () => props.option,
  (option) => instance?.setOption(option, { notMerge: true }),
)
onBeforeUnmount(() => {
  observer?.disconnect()
  instance?.dispose()
})
</script>

<template>
  <div ref="container" class="workbench-chart" role="img" :aria-label="label" />
</template>
