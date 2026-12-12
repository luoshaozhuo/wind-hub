<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ElMessageBox } from 'element-plus'
import {
  Download,
  Finished,
  Plus,
  RefreshLeft,
  VideoPause,
  VideoPlay,
  View,
} from '@element-plus/icons-vue'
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
  maxRecordingMinutes,
  validRecordingMinutes,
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
const duration = ref<number | undefined>(1)
const stopReason = ref<'manual' | 'elapsed'>('manual')
const recording = ref<WaveRecording>()
const review = ref(false)
const downloaded = ref(false)
const confirming = ref(false)
const locked = computed(() => reviewing.value || confirming.value)
const reviewing = computed(() => isRecording.value || review.value)
const canStart = computed(
  () =>
    props.active &&
    !paused.value &&
    !isRecording.value &&
    !confirming.value &&
    validRecordingMinutes(duration.value),
)
const takeChannels = ref<Channel[]>([])
const isRecording = computed(() => recording.value?.endedAt === null)
const frames = computed(() => recording.value?.frames.length ?? 0)
let channelId = 1
let timer: number | undefined
let deadlineTimer: number | undefined
const last = <T,>(items: T[]) => items[items.length - 1]
const second = (at: number) => Math.floor(at / 1000) * 1000

function seed(channel: Channel, at: number) {
  channel.samples = rollingWave([], at, channel.point, device.value, true)
}
function tick(at = second(Date.now())) {
  if (recording.value && isRecording.value) {
    const take = recording.value
    if (Date.now() >= take.deadline) {
      finishRecording('elapsed')
      return
    }
    captureFrame(
      take,
      at,
      take.points.map((point) => syntheticWave(at, point, take.device)),
    )
  } else if (!review.value) {
    for (const channel of channels.value)
      channel.samples = rollingWave(channel.samples, at, channel.point, device.value)
  }
}
function addChannel() {
  if (locked.value) return
  const point =
    analysisPoints.find(({ id }) => !channels.value.some((channel) => channel.point === id)) ??
    analysisPoints[channels.value.length % analysisPoints.length]!
  const channel: Channel = { id: ++channelId, point: point.id, samples: [] }
  seed(channel, last(channels.value[0]!.samples)?.at ?? Date.now())
  channels.value.push(channel)
}
function removeChannel(id: number) {
  if (!locked.value && channels.value.length > 1)
    channels.value = channels.value.filter((channel) => channel.id !== id)
}
function switchPoint(channel: Channel, point: WavePoint) {
  if (locked.value) return
  channel.point = point
  seed(channel, last(channel.samples)?.at ?? Date.now())
}
async function beginRecording() {
  if (!canStart.value) return
  if (frames.value && !downloaded.value) {
    confirming.value = true
    try {
      await ElMessageBox.confirm('上一段录波尚未下载，开始新录波将替换它。', '开始新录波', {
        confirmButtonText: '替换并开始',
        cancelButtonText: '保留上一段',
        type: 'warning',
      })
    } catch {
      return
    } finally {
      confirming.value = false
    }
  }
  const minutes = duration.value
  if (!canStart.value || !validRecordingMinutes(minutes)) return
  const at = Date.now()
  takeChannels.value = channels.value.map(({ id, point }) => ({ id, point, samples: [] }))
  recording.value = newRecording(
    device.value,
    takeChannels.value.map(({ point }) => point),
    at,
    minutes,
  )
  stopReason.value = 'manual'
  deadlineTimer = window.setTimeout(() => finishRecording('elapsed'), minutes * 60_000)
  review.value = false
  downloaded.value = false
  tick(at)
}
function finishRecording(reason: 'manual' | 'elapsed' = 'manual') {
  const take = recording.value
  if (!take || !isRecording.value) return
  if (deadlineTimer !== undefined) window.clearTimeout(deadlineTimer)
  deadlineTimer = undefined
  const now = Date.now()
  stopReason.value = now >= take.deadline ? 'elapsed' : reason
  take.endedAt = Math.min(now, take.deadline)
  review.value = true
}
function returnToLive() {
  if (isRecording.value || confirming.value) return
  review.value = false
  const at = Date.now()
  for (const channel of channels.value) seed(channel, at)
}
function exportTake() {
  if (!recording.value || isRecording.value || !frames.value || confirming.value) return
  downloadRecording(recording.value)
  downloaded.value = true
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
  [() => props.active, paused, review],
  ([enabled, frozen, reviewingTake]) => {
    stopTimer()
    if (!enabled) finishRecording()
    if (!enabled || frozen || reviewingTake) return
    tick()
    timer = window.setInterval(() => tick(), 1000)
  },
  { immediate: true },
)
onBeforeUnmount(() => {
  stopTimer()
  finishRecording()
})

const cards = computed(() =>
  (reviewing.value ? takeChannels.value : channels.value).map((channel, index) => {
    const metric = analysisPoints.find(({ id }) => id === channel.point) ?? analysisPoints[0]
    const take = reviewing.value ? recording.value : undefined
    const samples = take
      ? take.frames.map(({ at, values }) => ({ at, value: values[index] ?? null }))
      : channel.samples
    const latest = last(samples)
    const end = latest?.at
    const base = workbenchTimeSeries(metric.unit)
    const option: EChartsOption = {
      ...base,
      animation: false,
      dataZoom: review.value ? [{ type: 'inside', filterMode: 'none', xAxisIndex: 0 }] : [],
      grid: { ...base.grid, top: 25, bottom: 22 },
      xAxis: {
        ...base.xAxis,
        min: take ? take.startedAt : end == null ? undefined : end - waveformWindowMs,
        max: take && end === take.startedAt ? end + 1000 : end,
        splitNumber: 3,
        axisLabel: { ...base.xAxis.axisLabel, hideOverlap: true, formatter: '{HH}:{mm}:{ss}' },
      },
      series: [
        {
          name: metric.label,
          type: 'line',
          data: samples.map(({ at, value }) => [at, value]),
          showSymbol: samples.length === 1,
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
    description="Mock 模拟信号 · 每秒 1 点 · 实时预览滚动 60 秒；单次录波最长 1 小时。"
  >
    <template #actions>
      <el-tag
        size="small"
        effect="plain"
        :type="isRecording ? 'danger' : paused || review ? 'info' : 'success'"
      >
        {{ isRecording ? '录波中' : review ? '录波已停止' : paused ? '已暂停' : '采样中' }}
      </el-tag>
      <el-button-group class="recording-actions" aria-label="录波控制">
        <el-button
          size="small"
          :icon="paused ? VideoPlay : VideoPause"
          :disabled="locked"
          @click="paused = !paused"
        >
          {{ paused ? '继续' : '暂停' }}
        </el-button>
        <el-button
          v-if="isRecording"
          size="small"
          type="danger"
          plain
          :icon="Finished"
          @click="finishRecording()"
        >
          停止录波
        </el-button>
        <el-button
          v-else
          size="small"
          type="primary"
          class="app-primary-action"
          :icon="VideoPlay"
          :disabled="!canStart"
          @click="beginRecording"
        >
          开始录波
        </el-button>
        <el-button
          size="small"
          :icon="Download"
          :disabled="isRecording || !frames || confirming"
          @click="exportTake"
        >
          下载录波 CSV
        </el-button>
      </el-button-group>
      <el-button
        v-if="review"
        size="small"
        text
        :icon="RefreshLeft"
        :disabled="confirming"
        @click="returnToLive"
      >
        返回实时
      </el-button>
      <el-button
        v-else-if="recording && !isRecording"
        size="small"
        text
        :icon="View"
        :disabled="confirming"
        @click="review = true"
      >
        查看上次录波
      </el-button>
    </template>
    <div class="recording-controls">
      <el-form label-position="top" class="device-select" @submit.prevent>
        <el-form-item label="共享设备">
          <el-select
            :model-value="reviewing ? recording?.device : device"
            aria-label="实时设备"
            :disabled="locked"
            @update:model-value="device = $event"
          >
            <el-option v-for="id in analysisDevices" :key="id" :label="id" :value="id" />
          </el-select>
        </el-form-item>
        <el-form-item label="录波时长（分钟）">
          <el-input-number
            v-model="duration"
            :min="1"
            :max="maxRecordingMinutes"
            :step="1"
            step-strictly
            controls-position="right"
            aria-label="录波时长（分钟）"
            :disabled="isRecording || confirming"
          />
        </el-form-item>
      </el-form>
      <p v-if="recording" class="app-caption" aria-live="off">
        {{
          isRecording
            ? '将于 ' + formatTimestamp(new Date(recording.deadline)) + ' 自动停止'
            : stopReason === 'elapsed'
              ? '已到设定时长，自动停止'
              : '录波已停止'
        }}
        · {{ recording.device }} · {{ frames }} 帧 / {{ recording.points.length }} 通道
        <template v-if="frames">
          · {{ formatTimestamp(new Date(recording.startedAt)) }} 至
          {{ formatTimestamp(new Date(last(recording.frames)!.at)) }}</template
        >
      </p>
    </div>
    <p v-if="review" class="app-caption">可滚动缩放录波图；不影响完整 CSV。</p>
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
              :disabled="locked"
              @update:model-value="switchPoint(channel, $event)"
            >
              <el-option
                v-for="item in analysisPoints"
                :key="item.id"
                :label="item.label"
                :value="item.id"
              />
            </el-select>
            <el-button
              v-if="!reviewing && channels.length > 1"
              size="small"
              text
              :disabled="locked"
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
      <el-button
        class="wave-add"
        :icon="Plus"
        aria-label="添加通道"
        :disabled="locked"
        @click="addChannel"
      />
    </div>
  </WorkbenchPanel>
</template>

<style scoped>
.recording-controls {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: var(--app-space-3);
}
.device-select {
  display: flex;
  flex-wrap: wrap;
  gap: var(--app-space-3);
}
.device-select .el-select {
  width: var(--app-field-width-md);
  max-width: 100%;
}
.device-select :deep(.el-form-item) {
  margin: 0;
}
.wave-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, var(--app-field-width-md)), 1fr));
  gap: var(--app-space-2);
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
.wave-cards :deep(.el-card__header),
.wave-cards :deep(.el-card__body) {
  padding: var(--app-space-2);
}
.wave-cards :deep(.workbench-chart) {
  height: calc(var(--app-chart-height-sm) * 0.72);
}
.wave-add {
  justify-self: start;
  width: calc(var(--app-control-height) * 2);
  height: calc(var(--app-control-height) * 2);
  aspect-ratio: 1;
  margin: 0;
}
</style>
