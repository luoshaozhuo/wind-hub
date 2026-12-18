<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import type { EChartsOption, CustomSeriesOption } from 'echarts'
import { trace, lanesFor } from '../../api/controlHistory'
import { darkTheme } from '../../composables/theme'
import { baseChartOption, workbenchTrendLanes, workbenchTrendPalette } from '../../utils/chartTheme'
import WorkbenchChart from './WorkbenchChart.vue'
import WorkbenchPanel from './WorkbenchPanel.vue'
const props = defineProps<{ farm: string; devices: string[] }>()
const device = ref(props.devices[0] ?? '')
watch(
  () => props.devices,
  (ids) => {
    if (!ids.includes(device.value)) device.value = ids[0] ?? ''
  },
)
const end = ref(new Date())
const seconds = ref(60)
const range = ref({ to: end.value.getTime(), duration: 60 })
function load() {
  if (
    end.value &&
    range.value.to === end.value.getTime() &&
    range.value.duration === seconds.value
  ) {
    void refetch()
    return
  }
  if (end.value) range.value = { to: end.value.getTime(), duration: seconds.value }
}
const { data, error, isFetching, refetch } = useQuery({
  queryKey: computed(() => ['control-history', props.farm, device.value, range.value] as const),
  queryFn: ({ queryKey: [, farm, id, { to, duration }], signal }) =>
    trace(farm, id, to - duration * 1000, to, signal),
  enabled: computed(() => !!device.value),
  retry: false,
  gcTime: 0,
  refetchOnWindowFocus: false,
})
const lanes = computed(() => lanesFor(data.value?.records ?? [], data.value?.start ?? 0))
const height = computed(() => 110 * lanes.value.length + 72)
const option = computed<EChartsOption>(() => {
  void darkTheme.value
  const base = baseChartOption()
  const colors = workbenchTrendPalette(lanes.value.length)
  const duration = range.value.duration * 1000
  const indices = lanes.value.map((_, i) => i)
  const axes = workbenchTrendLanes(
    lanes.value.map(({ unit }, i) => ({ unit, color: colors[i]! })),
    { top: 32, height: height.value - 40, laneGap: 35, axisInset: 10 },
  )
  const series: CustomSeriesOption[] = lanes.value.map(({ name, points }, i) => ({
    type: 'custom',
    name,
    clip: true,
    xAxisIndex: i,
    yAxisIndex: i,
    encode: { x: 0, y: 1 },
    data: points.map((p, j) => [p.at, p.value, j]),
    renderItem(params, api) {
      if (params.coordSys.type !== 'cartesian2d') return
      const [x, y] = api.coord([api.value(0), api.value(1)])
      const grid = params.coordSys as { type: string; y: number; height: number }
      const bottom = grid.y + grid.height
      const color =
        points[Number(api.value(2))]?.row.quality === 'GOOD'
          ? colors[i]
          : colors[(i + 1) % colors.length]
      return {
        type: 'group',
        children: [
          {
            type: 'line',
            shape: { x1: x, y1: y, x2: x, y2: bottom },
            style: { stroke: color, lineWidth: 1, opacity: 0.55 },
          },
          { type: 'circle', shape: { cx: x, cy: y, r: 3.5 }, style: { fill: color } },
        ],
      }
    },
  }))
  return {
    ...base,
    ...axes,
    title: lanes.value.map((lane, i) => ({
      text:
        lane.name +
        (lane.points.length ? '' : ' · 缺少可定位证据') +
        (lane.missing ? ' · ' + lane.missing + ' 条缺时标或数值' : ''),
      left: 64,
      top: 110 * i,
      textStyle: { ...base.textStyle, color: colors[i], fontWeight: 'normal' as const },
    })),
    xAxis: axes.xAxis.map((axis) => ({
      ...axis,
      type: 'value' as const,
      min: 0,
      max: duration,
      axisPointer: { show: true, snap: false },
      axisLine: { ...axis.axisLine, show: true },
      axisLabel: {
        ...axis.axisLabel,
        formatter: (v: number) =>
          new Date((data.value?.start ?? 0) + v).toISOString().slice(11, 23),
      },
    })),
    dataZoom: [
      { type: 'inside', xAxisIndex: indices, filterMode: 'weakFilter' },
      { type: 'slider', xAxisIndex: indices, bottom: 2, height: 20, showDetail: false },
    ],
    tooltip: {
      ...base.tooltip,
      trigger: 'item',
      renderMode: 'richText',
      formatter: (params) => {
        const info = Array.isArray(params) ? params[0] : params
        const point = lanes.value[info.seriesIndex ?? 0]?.points[info.dataIndex]
        if (!point) return ''
        const r = point.row
        return [
          r.signal_id + '  ' + point.value + ' ' + r.unit,
          '源时间 ' + r.source_ns + ' ns',
          '接收时间 ' + r.received_ns + ' ns',
          r.clock_source + ' · ' + r.sync_quality + ' · ' + r.quality,
          '周期 ' + (r.cycle_id || '—'),
          '请求 ' + (r.request_id || '—'),
          '命令 ' + (r.command_id || '—'),
        ].join('\n')
      },
    },
    series,
  }
})
</script>
<template>
  <WorkbenchPanel
    title="控制时序"
    description="横轴为 UTC 时间。拖动下方滑块或滚轮缩放，悬停标记可查看原始时标。"
    compact
  >
    <div class="trace-controls">
      <el-select v-model="device" aria-label="时序设备" style="width: 160px"
        ><el-option v-for="id in devices" :key="id" :value="id" :label="id"
      /></el-select>
      <el-date-picker
        v-model="end"
        type="datetime"
        :clearable="false"
        placeholder="截止时间（本地）"
        aria-label="截止时间"
      />
      <el-select v-model="seconds" aria-label="查询时长" style="width: 120px"
        ><el-option v-for="s in [10, 60, 300, 600]" :key="s" :value="s" :label="s + ' 秒'"
      /></el-select>
      <el-button type="primary" :disabled="!device || !end" :loading="isFetching" @click="load"
        >查询</el-button
      >
    </div>
    <el-empty v-if="!device" description="当前风场无可用设备" />
    <el-result v-else-if="error" icon="warning" :title="error.message" />
    <template v-else-if="data">
      <p class="app-caption">
        {{ new Date(data.start).toISOString() }} 至 {{ new Date(data.end).toISOString() }} ·
        {{ data.records.length }} 条证据 · {{ data.complete ? '完整' : '存在缺口' }}
      </p>
      <p
        v-for="message in [...new Set(data.gaps.map((g) => g.reason))]"
        :key="message"
        class="app-caption"
      >
        {{ message }}
      </p>
      <WorkbenchChart :option="option" label="五阶段控制时序" :style="{ height: height + 'px' }" />
    </template>
    <el-skeleton v-else animated />
  </WorkbenchPanel>
</template>
<style scoped>
.trace-controls {
  display: flex;
  gap: var(--app-space-2);
  flex-wrap: wrap;
  align-items: center;
}
</style>
