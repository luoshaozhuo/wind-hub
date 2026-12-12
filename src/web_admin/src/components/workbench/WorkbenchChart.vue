<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'
import type { ZoomSelection } from '../../domain/sampleRange'

const props = defineProps<{ option: EChartsOption; label: string; rangeSliderId?: string }>()
const emit = defineEmits<{ zoomRange: [selection: ZoomSelection] }>()
const container = ref<HTMLElement>()
let instance: echarts.ECharts | undefined
let observer: ResizeObserver | undefined

onMounted(() => {
  if (!container.value) return
  instance = echarts.init(container.value)
  instance.setOption(props.option)
  instance.on('datazoom', () => {
    if (!props.rangeSliderId) return
    const zoom = instance?.getOption().dataZoom as
      { id?: string; start?: number; end?: number }[] | undefined
    const current = zoom?.find(({ id }) => id === props.rangeSliderId)
    if (current && typeof current.start === 'number' && typeof current.end === 'number')
      emit('zoomRange', { start: current.start, end: current.end })
  })
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(() => instance?.resize())
    observer.observe(container.value)
  }
})
watch(
  () => props.option,
  (option) => instance?.setOption(option, { notMerge: true }),
)
function resetZoom() {
  if (props.rangeSliderId)
    instance?.dispatchAction({
      type: 'dataZoom',
      dataZoomId: props.rangeSliderId,
      start: 0,
      end: 100,
    })
}
defineExpose({ resetZoom })
onBeforeUnmount(() => {
  observer?.disconnect()
  instance?.dispose()
})
</script>

<template>
  <div ref="container" class="workbench-chart" role="img" :aria-label="label" />
</template>
