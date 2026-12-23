<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'
import { readTrendPreference, writeTrendPreference } from '../../composables/useTrendPreference'
import type { ZoomSelection } from '../../domain/sampleRange'

type TimeCursor = { at: number; index: number; source: boolean; seriesIndex?: number }
type CursorPoint = { at: number; value: number; axis: number; seriesIndex: number; color: string }
type AxisPointerEvent = { axesInfo?: { axisDim: string; value: number }[] }
const props = defineProps<{
  option: EChartsOption
  label: string
  rangeSliderId?: string
  linkTimeCursor?: boolean
  timeCursor?: TimeCursor
  cursorPoints?: readonly CursorPoint[]
  mergeLive?: boolean
  structureKey?: string
  legendPreference?: string
  lastSample?: number
}>()
const emit = defineEmits<{
  zoomRange: [selection: ZoomSelection]
  datum: [index: number]
  seriesSelect: [name: string]
  timeCursor: [at?: number]
  legendChange: [selected: Record<string, boolean>]
}>()
const container = ref<HTMLElement>()
let instance: echarts.ECharts | undefined
let observer: ResizeObserver | undefined
let legendScroll = 0
const pointLayer = new echarts.graphic.Group({ silent: true })
function drawCursorPoints() {
  if (!instance || !props.cursorPoints) return
  pointLayer.removeAll()
  if (!props.cursorPoints.length) return
  const option = instance.getOption()
  const selected = (option.legend as { selected?: Record<string, boolean> }[] | undefined)?.[0]
    ?.selected
  const series = option.series as { name?: string }[] | undefined
  const fill = getComputedStyle(document.documentElement)
    .getPropertyValue('--app-bg-surface')
    .trim()
  for (const { at, value, axis, seriesIndex, color } of props.cursorPoints) {
    const name = series?.[seriesIndex]?.name
    if (name && selected?.[name] === false) continue
    const pixel = instance.convertToPixel({ xAxisIndex: axis, yAxisIndex: axis }, [at, value])
    if (!Array.isArray(pixel) || !pixel.every(Number.isFinite)) continue
    if (!instance.containPixel({ gridIndex: axis }, pixel)) continue
    pointLayer.add(
      new echarts.graphic.Circle({
        silent: true,
        z: 1000,
        shape: { cx: pixel[0], cy: pixel[1], r: 3.5 },
        style: { fill, stroke: color, lineWidth: 2 },
      }),
    )
  }
}

const legendKey = () => JSON.stringify(['wind-hub/trend-legend/v1', props.legendPreference])
function withLegend(option: EChartsOption): EChartsOption {
  if (!option.legend || Array.isArray(option.legend)) return option
  const series = Array.isArray(option.series) ? option.series : [option.series]
  const names = series
    .map((item) => item?.name)
    .filter((name): name is string => typeof name === 'string')
  const chosen = props.legendPreference ? readTrendPreference(legendKey(), names, names) : undefined
  return {
    ...option,
    legend: {
      ...option.legend,
      ...(option.legend.type === 'scroll'
        ? { scrollDataIndex: Math.min(legendScroll, Math.max(0, names.length - 1)) }
        : {}),
      ...(chosen
        ? { selected: Object.fromEntries(names.map((name) => [name, chosen.includes(name)])) }
        : {}),
    },
  }
}

onMounted(() => {
  if (!container.value) return
  instance = echarts.init(container.value)
  instance.setOption(withLegend(props.option))
  instance.on('click', (e) => {
    if (e.componentType === 'series' && e.seriesName) emit('seriesSelect', e.seriesName)
    if (e.componentType === 'series' && Number.isInteger(e.dataIndex)) emit('datum', e.dataIndex)
  })
  if (props.cursorPoints) {
    instance.getZr().add(pointLayer)
    drawCursorPoints()
  }
  instance.on('legendscroll', (event) => {
    const { scrollDataIndex } = event as { scrollDataIndex?: number }
    if (scrollDataIndex !== undefined) legendScroll = scrollDataIndex
  })
  instance.on('legendselectchanged', (event) => {
    const { selected } = event as { selected: Record<string, boolean> }
    if (props.legendPreference)
      writeTrendPreference(
        legendKey(),
        Object.keys(selected).filter((name) => selected[name]),
      )
    drawCursorPoints()
    emit('legendChange', selected)
  })
  if (props.linkTimeCursor) {
    instance.on('updateAxisPointer', (payload) => {
      const at = (payload as AxisPointerEvent).axesInfo?.find(
        ({ axisDim }) => axisDim === 'x',
      )?.value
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
    observer = new ResizeObserver(() => {
      instance?.resize()
      drawCursorPoints()
    })
    observer.observe(container.value)
  }
})
watch(
  [() => props.option, () => props.timeCursor, () => props.structureKey, () => props.cursorPoints],
  ([option, cursor, structure], [previousOption, previousCursor, previousStructure]) => {
    const optionChanged = option !== previousOption
    if (optionChanged) {
      const merge = props.mergeLive && structure === previousStructure
      instance?.setOption(merge ? option : withLegend(option), { notMerge: !merge })
    }
    drawCursorPoints()
    if (!props.linkTimeCursor) return
    if (cursor && cursor.index >= 0 && (!cursor.source || optionChanged)) {
      instance?.dispatchAction(
        {
          type: 'updateAxisPointer',
          seriesIndex: cursor.seriesIndex ?? 0,
          dataIndex: cursor.index,
          axesInfo: [{ axisDim: 'x', axisIndex: 0, value: cursor.at }],
        },
        { silent: true },
      )
    } else if ((!cursor || cursor.index < 0) && previousCursor) {
      instance?.dispatchAction(
        { type: 'updateAxisPointer', currTrigger: 'leave' },
        { silent: true },
      )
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
  <div
    ref="container"
    class="workbench-chart"
    role="img"
    :aria-label="label"
    :data-last-sample="lastSample"
  />
</template>
