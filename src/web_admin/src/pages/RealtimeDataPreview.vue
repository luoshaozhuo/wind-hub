<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import type { EChartsOption } from 'echarts'
import { analysisDevices, analysisPoints } from '../domain/workbench'
import { rollingWave, waveformWindowMs, type WaveSample } from '../mocks/realtimeWaveform'
import { workbenchTimeSeries } from '../utils/chartTheme'
import { formatTimestamp } from '../utils/format'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'

const props = defineProps<{ active: boolean }>()
const device = ref<string>(analysisDevices[0])
const point = ref<(typeof analysisPoints)[number]['id']>(analysisPoints[0].id)
const samples = ref<WaveSample[]>([])
const paused = ref(false)
let timer: number | undefined
const metric = computed(
  () => analysisPoints.find(({ id }) => id === point.value) ?? analysisPoints[0],
)
const latest = computed(() => samples.value[samples.value.length - 1])
function tick(initialize = false) {
  samples.value = rollingWave(samples.value, Date.now(), point.value, device.value, initialize)
}
function stop() {
  if (timer != null) window.clearInterval(timer)
  timer = undefined
}
watch([device, point], () => tick(true), { immediate: true })
watch(
  [() => props.active, paused],
  ([enabled, freeze]) => {
    stop()
    if (!enabled || freeze) return
    tick()
    timer = window.setInterval(tick, 1000, false)
  },
  { immediate: true },
)
onBeforeUnmount(stop)
const option = computed<EChartsOption>(() => {
  const base = workbenchTimeSeries(metric.value.unit)
  const end = latest.value?.at
  return {
    ...base,
    grid: { ...base.grid, top: 25, bottom: 22 },
    xAxis: { ...base.xAxis, min: end == null ? undefined : end - waveformWindowMs, max: end },
    series: [
      {
        name: metric.value.label,
        type: 'line',
        data: samples.value.map(({ at, value }) => [at, value]),
        showSymbol: false,
        connectNulls: false,
        lineStyle: { width: 2 },
      },
    ],
  }
})
</script>

<template>
  <WorkbenchPanel
    compact
    title="实时波形"
    description="Mock 模拟信号 · 每秒 1 点 · 最近 60 秒。不是现场录波。"
  >
    <template #actions>
      <el-tag size="small" effect="plain" :type="paused ? 'info' : 'success'">{{
        paused ? '已暂停' : '采样中'
      }}</el-tag>
      <el-button size="small" type="primary" plain @click="paused = !paused">{{
        paused ? '继续' : '暂停'
      }}</el-button>
    </template>
    <el-form class="workbench-query" label-position="top">
      <el-form-item label="设备">
        <el-select v-model="device" aria-label="实时设备">
          <el-option v-for="id in analysisDevices" :key="id" :label="id" :value="id" />
        </el-select>
      </el-form-item>
      <el-form-item label="测点">
        <el-select v-model="point" aria-label="实时测点">
          <el-option
            v-for="item in analysisPoints"
            :key="item.id"
            :label="item.label"
            :value="item.id"
          />
        </el-select>
      </el-form-item>
    </el-form>
    <WorkbenchChart :option="option" label="实时滚动波形" />
    <p v-if="latest" class="app-caption" aria-label="最近采样">
      最近采样 {{ formatTimestamp(new Date(latest.at)) }} · {{ latest.value ?? '—' }}
      {{ metric.unit }}
    </p>
  </WorkbenchPanel>
</template>
