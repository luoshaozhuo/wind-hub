<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'
import { capabilityPoints, type Group, type Knot } from '../../domain/energyParameterFlow'

const props = defineProps<{ kind: 'wind' | 'capability'; group: Group }>()
const emit = defineEmits<{ move: [index: number, point: Knot] }>()
const label = computed(() => (props.kind === 'wind' ? '风机功率曲线预览' : 'P/Q 能力可行域预览'))
const view = ref<HTMLElement>()
const handles = ref<{ index: number; left: number; top: number }[]>([])
const drag = ref<{ index: number; pointer: number }>()
let limits: { x: number; y: number } | undefined
let chart: echarts.ECharts | undefined
let observer: ResizeObserver | undefined
function theme(name: string) {
  return getComputedStyle(view.value!).getPropertyValue(name).trim()
}
function option(): EChartsOption {
  const wind = props.kind === 'wind'
  const series = wind
    ? (props.group.curve ?? []).map((k) =>
        Number.isFinite(k.wind) && Number.isFinite(k.power) ? [k.wind, k.power] : [null, null],
      )
    : capabilityPoints(props.group.values)
  const x = limits?.x ?? Math.min(80, Math.max(10, ...series.map((p) => Number(p[0] ?? 0) + 1)))
  const y =
    limits?.y ?? Math.ceil(Math.max(100, ...series.map((p) => Number(p[1] ?? 0) * 1.1)) / 100) * 100
  const ink = theme('--el-text-color-secondary')
  const border = theme('--el-border-color-light')
  return {
    animation: false,
    color: [theme('--el-color-primary')],
    textStyle: { color: ink },
    grid: { left: 60, right: 24, top: 35, bottom: 35 },
    xAxis: {
      type: 'value',
      name: wind ? '风速 m/s' : 'P / kW',
      nameLocation: 'middle',
      nameGap: 22,
      ...(wind ? { min: 0, max: x } : { scale: true }),
      splitLine: { lineStyle: { color: border } },
      axisLabel: {
        hideOverlap: true,
        color: ink,
        formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 1 }),
      },
    },
    yAxis: {
      type: 'value',
      name: wind ? '功率 kW' : 'Q / kvar',
      ...(wind ? { min: 0, max: y } : { scale: true }),
      splitLine: { lineStyle: { color: border } },
      axisLabel: {
        hideOverlap: true,
        color: ink,
        formatter: (v: number) => v.toLocaleString('zh-CN', { maximumFractionDigits: 1 }),
      },
    },
    tooltip: {
      trigger: 'item',
      transitionDuration: 0,
      hideDelay: 0,
      enterable: false,
      backgroundColor: theme('--el-bg-color'),
      borderColor: border,
      textStyle: { color: theme('--el-text-color-primary') },
    },
    series: [{ type: 'line', data: series, showSymbol: false, lineStyle: { width: 2 } }],
  }
}
function redraw() {
  if (!chart) return
  chart.setOption(option(), { notMerge: true })
  handles.value = (props.kind === 'wind' ? (props.group.curve ?? []) : []).flatMap((p, index) => {
    const xy = chart!.convertToPixel({ xAxisIndex: 0, yAxisIndex: 0 }, [p.wind, p.power])
    return Array.isArray(xy) && xy.every(Number.isFinite)
      ? [{ index, left: xy[0]!, top: xy[1]! }]
      : []
  })
}
function start(event: PointerEvent, index: number) {
  if (!chart || event.button !== 0) return
  const o = chart.getOption() as { xAxis: { max: number }[]; yAxis: { max: number }[] }
  limits = { x: o.xAxis[0]!.max, y: o.yAxis[0]!.max }
  ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
  drag.value = { index, pointer: event.pointerId }
}
function move(event: PointerEvent) {
  const active = drag.value
  if (!active || event.pointerId !== active.pointer || !chart || !view.value || !limits) return
  const box = view.value.getBoundingClientRect()
  const point = chart.convertFromPixel({ xAxisIndex: 0, yAxisIndex: 0 }, [
    event.clientX - box.left - view.value.clientLeft,
    event.clientY - box.top - view.value.clientTop,
  ])
  if (!Array.isArray(point) || !point.every(Number.isFinite)) return
  const series = props.group.curve ?? []
  const low = series[active.index - 1] ? series[active.index - 1]!.wind + 0.01 : 0
  const high = series[active.index + 1] ? series[active.index + 1]!.wind - 0.01 : 80
  if (low > high || !Number.isFinite(low) || !Number.isFinite(high)) return
  const wind = Math.min(high, Math.max(low, Math.round(point[0]! * 100) / 100))
  const power = Math.min(1000000, Math.max(0, Math.round(point[1]! * 10) / 10))
  emit('move', active.index, { wind, power })
}
function finish(event: PointerEvent) {
  if (event.pointerId !== drag.value?.pointer) return
  drag.value = undefined
  limits = undefined
  redraw()
}
onMounted(() => {
  if (!view.value) return
  chart = echarts.init(view.value)
  redraw()
  observer = new ResizeObserver(() => {
    chart?.resize()
    redraw()
  })
  observer.observe(view.value)
})
watch(() => props.group, redraw)
onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>
<template>
  <div class="parameter-chart" :aria-label="label">
    <div ref="view" class="parameter-preview-canvas" role="img" :aria-label="label" />
    <span
      v-for="p in handles"
      :key="p.index"
      class="curve-handle"
      :class="{ 'is-dragging': drag?.index === p.index }"
      :style="{ left: p.left + 'px', top: p.top + 'px' }"
      :data-curve-point="p.index"
      aria-hidden="true"
      @pointerdown.prevent="start($event, p.index)"
      @pointermove="move"
      @pointerup="finish"
      @pointercancel="finish"
      @lostpointercapture="finish"
    />
  </div>
</template>
<style scoped>
.parameter-chart {
  position: relative;
  height: 210px;
  border: var(--app-line-thin) var(--app-border-soft);
  border-radius: var(--app-panel-radius);
  background: var(--app-bg-surface);
}
.parameter-preview-canvas {
  width: 100%;
  height: 100%;
}
.curve-handle {
  position: absolute;
  transform: translate(-50%, -50%);
  width: 10px;
  height: 10px;
  border: var(--app-line-strong) var(--el-color-primary);
  border-radius: var(--app-radius-circle);
  background: var(--el-bg-color);
  cursor: grab;
  touch-action: none;
}
.curve-handle:hover,
.curve-handle.is-dragging {
  background: var(--el-color-primary-light-5);
}
.curve-handle.is-dragging {
  cursor: grabbing;
}
</style>
