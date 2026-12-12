<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'
import type { ZoomSelection } from '../../domain/sampleRange'

type TimeCursor = { at: number; index: number; source: boolean }
type AxisPointerEvent = { axesInfo?: { axisDim: string; value: number }[] }
const props = defineProps<{
  option: EChartsOption
  label: string
  rangeSliderId?: string
  linkTimeCursor?: boolean
  timeCursor?: TimeCursor
}>()
const emit = defineEmits<{
  zoomRange: [selection: ZoomSelection]
  timeCursor: [at?: number]
}>()
const container = ref<HTMLElement>()
let instance: echarts.ECharts | undefined
let observer: ResizeObserver | undefined

onMounted(() => {
  if (!container.value) return
  instance = echarts.init(container.value)
  instance.setOption(props.option)
  if (props.linkTimeCursor) {
    instance.on('updateAxisPointer', (payload) => {
      const at = (payload as AxisPointerEvent).axesInfo?.find(({ axisDim }) => axisDim === 'x')?.value
      emit('timeCursor', at)
    })
  }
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
  [() => props.option, () => props.timeCursor],
  ([option, cursor], [previousOption, previousCursor]) => {
    const optionChanged = option !== previousOption
    if (optionChanged) instance?.setOption(option, { notMerge: true })
    if (!props.linkTimeCursor) return
    if (cursor && cursor.index >= 0 && (!cursor.source || optionChanged)) {
      instance?.dispatchAction(
        {
          type: 'updateAxisPointer',
          seriesIndex: 0,
          dataIndex: cursor.index,
          axesInfo: [{ axisDim: 'x', axisIndex: 0, value: cursor.at }],
        },
        { silent: true },
      )
    } else if ((!cursor || cursor.index < 0) && previousCursor) {
      instance?.dispatchAction({ type: 'updateAxisPointer', currTrigger: 'leave' }, { silent: true })
    }
  },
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
