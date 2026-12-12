<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import type { EChartsOption } from 'echarts'
import { analysisDevices, analysisPoints } from '../domain/workbench'
import {
  rollingWave,
  syntheticWave,
  waveformWindowMs,
  type WaveSample,
} from '../mocks/realtimeWaveform'
import {
  captureFrame,
  downloadRecording,
  newRecording,
  type WavePoint,
  type WaveRecording,
} from '../domain/waveRecording'
import { workbenchTimeSeries } from '../utils/chartTheme'
import { formatTimestamp } from '../utils/format'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'

type Channel = { id: number; point: WavePoint; samples: WaveSample[] }
const props = defineProps<{ active: boolean }>()
const device = ref<string>(analysisDevices[0])
const channels = ref<Channel[]>([{ id: 1, point: analysisPoints[0].id, samples: [] }])
const paused = ref(false)
const recording = ref<WaveRecording>()
const isRecording = computed(() => recording.value?.endedAt === null)
const frames = computed(() => recording.value?.frames.length ?? 0)
let channelId = 1
let timer: number | undefined
const last = <T,>(items: T[]) => items[items.length - 1]
const second = (at: number) => Math.floor(at / 1000) * 1000

function seed(channel: Channel, at: number) {
  channel.samples = rollingWave([], at, channel.point, device.value, true)
}
function tick() {
  const at = second(Date.now())
  for (const channel of channels.value)
    channel.samples = rollingWave(channel.samples, at, channel.point, device.value)
  if (recording.value && isRecording.value) {
    const take = recording.value
    captureFrame(
      take,
      at,
      take.points.map((point) => syntheticWave(at, point, take.device)),
    )
  }
}
function addChannel() {
  if (isRecording.value) return
  const point = analysisPoints.find(
    ({ id }) => !channels.value.some((channel) => channel.point === id),
  )
  if (!point) return
  const channel: Channel = { id: ++channelId, point: point.id, samples: [] }
  seed(channel, last(channels.value[0]!.samples)?.at ?? Date.now())
  channels.value.push(channel)
}
function removeChannel(id: number) {
  if (!isRecording.value && channels.value.length > 1)
    channels.value = channels.value.filter((channel) => channel.id !== id)
}
function switchPoint(channel: Channel, point: WavePoint) {
  if (
    isRecording.value ||
    channels.value.some((item) => item.id !== channel.id && item.point === point)
  )
    return
  channel.point = point
  seed(channel, last(channel.samples)?.at ?? Date.now())
}
function beginRecording() {
  if (isRecording.value || !props.active || paused.value) return
  const at = second(Date.now())
  recording.value = newRecording(
    device.value,
    channels.value.map(({ point }) => point),
    at,
  )
  tick()
}
function finishRecording() {
  if (recording.value && isRecording.value) recording.value.endedAt = Date.now()
}
function stopTimer() {
  if (timer != null) window.clearInterval(timer)
  timer = undefined
}
watch(
  device,
  () => {
    const at = Date.now()
    for (const channel of channels.value) seed(channel, at)
  },
  { immediate: true },
)
watch(
  [() => props.active, paused],
  ([enabled, frozen]) => {
    stopTimer()
    if (!enabled) finishRecording()
    if (!enabled || frozen) return
    tick()
    timer = window.setInterval(tick, 1000)
  },
  { immediate: true },
)
onBeforeUnmount(() => {
  stopTimer()
  finishRecording()
})

const cards = computed(() =>
  channels.value.map((channel) => {
    const metric = analysisPoints.find(({ id }) => id === channel.point) ?? analysisPoints[0]
    const latest = last(channel.samples)
    const end = latest?.at
    const base = workbenchTimeSeries(metric.unit)
    const option: EChartsOption = {
      ...base,
      animation: false,
      grid: { ...base.grid, top: 25, bottom: 22 },
      xAxis: { ...base.xAxis, min: end == null ? undefined : end - waveformWindowMs, max: end },
      series: [
        {
          name: metric.label,
          type: 'line',
          data: channel.samples.map(({ at, value }) => [at, value]),
          showSymbol: false,
          connectNulls: false,
          lineStyle: { width: 2 },
        },
      ],
    }
    return { channel, metric, latest, option }
  }),
)
</script>

<template>
  <WorkbenchPanel
    compact
    title="实时波形"
    description="Mock 模拟信号 · 每秒 1 点 · 图表显示最近 60 秒，不连接现场设备。"
  >
    <template #actions>
      <el-tag
        size="small"
        effect="plain"
        :type="isRecording ? 'danger' : paused ? 'info' : 'success'"
      >
        {{ isRecording ? '录波中' : paused ? '已暂停' : '采样中' }}
      </el-tag>
      <el-button size="small" plain :disabled="isRecording" @click="paused = !paused">{{
        paused ? '继续' : '暂停'
      }}</el-button>
      <el-button v-if="isRecording" size="small" type="danger" plain @click="finishRecording"
        >停止录波</el-button
      >
      <el-button
        v-else
        size="small"
        type="primary"
        class="app-primary-action"
        :disabled="paused"
        @click="beginRecording"
        >开始录波</el-button
      >
      <el-button
        size="small"
        :disabled="isRecording || !frames"
        @click="recording && downloadRecording(recording)"
        >下载录波 CSV</el-button
      >
    </template>
    <div class="recording-controls">
      <el-form label-position="top" class="device-select" @submit.prevent>
        <el-form-item label="共享设备">
          <el-select v-model="device" aria-label="实时设备" :disabled="isRecording">
            <el-option v-for="id in analysisDevices" :key="id" :label="id" :value="id" />
          </el-select>
        </el-form-item>
      </el-form>
      <p v-if="recording" class="app-caption" aria-live="off">
        {{ isRecording ? '设备与测点已锁定' : '录波已停止' }} · {{ recording.device }} ·
        {{ frames }} 帧 / {{ recording.points.length }} 通道
        <template v-if="frames">
          · {{ formatTimestamp(new Date(recording.startedAt)) }} 至
          {{ formatTimestamp(new Date(last(recording.frames)!.at)) }}</template
        >
      </p>
    </div>
    <div class="wave-cards">
      <el-card
        v-for="({ channel, metric, latest, option }, index) in cards"
        :key="channel.id"
        shadow="never"
      >
        <template #header>
          <div class="wave-card-header workbench-actions">
            <h3 class="app-panel-title">通道 {{ index + 1 }}</h3>
            <el-select
              :model-value="channel.point"
              :aria-label="'通道 ' + (index + 1) + ' 测点'"
              :disabled="isRecording"
              @update:model-value="switchPoint(channel, $event)"
            >
              <el-option
                v-for="item in analysisPoints"
                :key="item.id"
                :label="item.label"
                :value="item.id"
                :disabled="
                  channels.some((other) => other.id !== channel.id && other.point === item.id)
                "
              />
            </el-select>
            <el-button
              v-if="channels.length > 1"
              size="small"
              text
              :disabled="isRecording"
              :aria-label="'移除通道 ' + (index + 1)"
              @click="removeChannel(channel.id)"
              >移除</el-button
            >
          </div>
        </template>
        <WorkbenchChart
          :option="option"
          :label="'通道 ' + (index + 1) + ' · ' + metric.label + '实时波形'"
        />
        <p v-if="latest" class="app-caption">
          {{ formatTimestamp(new Date(latest.at)) }} · {{ latest.value ?? '—' }} {{ metric.unit }}
        </p>
      </el-card>
    </div>
    <div class="wave-footer">
      <el-button
        :icon="Plus"
        :disabled="isRecording || channels.length === analysisPoints.length"
        @click="addChannel"
        >添加通道</el-button
      >
      <span class="app-caption">每个通道配置独立测点，最多 {{ analysisPoints.length }} 个。</span>
    </div>
  </WorkbenchPanel>
</template>

<style scoped>
.recording-controls,
.wave-footer {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: var(--app-space-3);
}
.device-select {
  width: min(100%, var(--app-field-width-md));
}
.device-select :deep(.el-form-item) {
  margin: 0;
}
.wave-cards {
  display: grid;
  grid-template-columns: repeat(
    auto-fit,
    minmax(min(100%, calc(var(--app-field-width-md) * 2)), 1fr)
  );
  gap: var(--app-card-gap);
  margin-block: var(--app-space-3);
}
.wave-cards > * {
  min-width: 0;
}
.wave-card-header .el-select {
  width: min(100%, var(--app-field-width-md));
}
.wave-card-header h3,
.app-caption {
  margin: 0;
}
.wave-footer {
  align-items: center;
}
</style>
