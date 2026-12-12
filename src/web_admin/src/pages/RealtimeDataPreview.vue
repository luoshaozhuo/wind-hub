<script lang="ts">
type SavedTake = { recording: WaveRecording; stopReason: 'manual' | 'elapsed'; downloaded: boolean }
// Keep one completed take per farm in this app session; no persistence to disk.
const savedTakes = new Map<string, SavedTake>()
</script>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ElMessageBox } from 'element-plus'
import {
  Download,
  Minus,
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
import { waveformLine, workbenchWaveform } from '../utils/chartTheme'
import { formatTimestamp } from '../utils/format'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'

type Channel = { id: number; point: WavePoint; samples: WaveSample[] }
const props = defineProps<{ active: boolean; farm: string }>()
const savedTake = savedTakes.get(props.farm)
const device = ref<string>(savedTake?.recording.device ?? analysisDevices[0])
const channels = ref<Channel[]>(
  (savedTake?.recording.points ?? [analysisPoints[0].id]).map((point, index) => ({
    id: index + 1,
    point,
    samples: [],
  })),
)
const paused = ref(false)
const cursor = ref<{ channel: number; at: number }>()
function moveCursor(channel: number, at?: number) {
  if (at !== undefined) {
    if (cursor.value?.channel !== channel || cursor.value.at !== at) cursor.value = { channel, at }
  } else if (cursor.value?.channel === channel) {
    cursor.value = undefined
  }
}
const duration = ref<number | undefined>(1)
const stopReason = ref<'manual' | 'elapsed'>(savedTake?.stopReason ?? 'manual')
const recording = ref<WaveRecording | undefined>(savedTake?.recording)
const review = ref(Boolean(savedTake))
const downloaded = ref(savedTake?.downloaded ?? false)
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
const takeChannels = ref<Channel[]>(
  savedTake?.recording.points.map((point, index) => ({ id: index + 1, point, samples: [] })) ?? [],
)
const visiblePoints = computed(() =>
  (reviewing.value ? takeChannels.value : channels.value).map(({ point }) => point),
)
const canAddChannel = computed(() => !locked.value && channels.value.length < analysisPoints.length)
const isRecording = computed(() => recording.value?.endedAt === null)
const frames = computed(() => recording.value?.frames.length ?? 0)
let channelId = channels.value.length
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
function selectPoints(points: WavePoint[]) {
  if (locked.value || !points.length) return
  const uniquePoints = [...new Set(points)].filter((point) =>
    analysisPoints.some(({ id }) => id === point),
  )
  if (!uniquePoints.length) return
  const at = last(channels.value[0]?.samples ?? [])?.at ?? Date.now()
  cursor.value = undefined
  channels.value = uniquePoints.map((point) => {
    const existing = channels.value.find((channel) => channel.point === point)
    if (existing) return existing
    const channel: Channel = { id: ++channelId, point, samples: [] }
    seed(channel, at)
    return channel
  })
}
function addChannel() {
  if (!canAddChannel.value) return
  const next = analysisPoints.find(({ id }) => !visiblePoints.value.includes(id))
  if (next) selectPoints([...visiblePoints.value, next.id])
}
function removeChannel(point: WavePoint) {
  selectPoints(visiblePoints.value.filter((selected) => selected !== point))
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
  cursor.value = undefined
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
    cursor.value = undefined
    const at = Date.now()
    for (const channel of channels.value) seed(channel, at)
  },
  { immediate: true },
)
watch(
  [() => props.active, paused, review],
  ([enabled, frozen, reviewingTake]) => {
    stopTimer()
    cursor.value = undefined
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
  const take = recording.value
  if (take?.endedAt != null)
    savedTakes.set(props.farm, {
      recording: take,
      stopReason: stopReason.value,
      downloaded: downloaded.value,
    })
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
    const base = workbenchWaveform(metric.unit, metric.label)
    const option: EChartsOption = {
      ...base,
      dataZoom: review.value ? [{ type: 'inside', filterMode: 'none', xAxisIndex: 0 }] : [],
      xAxis: {
        ...base.xAxis,
        axisPointer: { snap: true },
        min: take ? take.startedAt : end == null ? undefined : end - waveformWindowMs,
        max: take && end === take.startedAt ? end + 1000 : end,
      },
      series: [
        {
          name: metric.label,
          ...waveformLine,
          data: samples.map(({ at, value }) => [at, value]),
          showSymbol: samples.length === 1,
        },
      ],
    }
    return { channel, metric, option, samples }
  }),
)
const status = computed(() => {
  if (isRecording.value) return { label: '录波中', tone: 'recording' }
  if (review.value)
    return {
      label: stopReason.value === 'elapsed' ? '已到设定时长，录波自动停止' : '录波已停止',
      tone: 'idle',
    }
  return !props.active || paused.value
    ? { label: '已暂停', tone: 'idle' }
    : { label: '采样中', tone: 'live' }
})
const statusTooltip = computed(() =>
  isRecording.value && recording.value
    ? '录波中 · 自动停止：' + formatTimestamp(new Date(recording.value.deadline))
    : status.value.label,
)
const actions = computed(() => [
  {
    id: 'play',
    icon: paused.value ? VideoPlay : VideoPause,
    label: paused.value ? '继续预览' : '暂停预览',
    disabled: locked.value,
    run: () => {
      paused.value = !paused.value
    },
  },
  {
    id: 'record',
    icon: null,
    label: isRecording.value ? '停止录波' : '开始录波',
    disabled: !isRecording.value && !canStart.value,
    run: () => (isRecording.value ? finishRecording() : beginRecording()),
  },
  {
    id: 'download',
    icon: Download,
    label: '下载录波 CSV',
    disabled: isRecording.value || !frames.value || confirming.value,
    run: exportTake,
  },
  {
    id: 'review',
    icon: review.value ? RefreshLeft : View,
    label: review.value ? '返回实时' : '查看上次录波',
    disabled: confirming.value || !recording.value || isRecording.value,
    run: () => {
      if (review.value) returnToLive()
      else review.value = true
    },
  },
])
</script>

<template>
  <WorkbenchPanel compact title="实时波形" class="waveform-panel">
    <template #actions>
      <div class="recording-actions" role="group" aria-label="录波控制">
        <el-tooltip :content="statusTooltip" placement="bottom">
          <span class="recording-status" :data-tone="status.tone" tabindex="0">
            <span class="recording-status-label" role="status">{{ status.label }}</span>
          </span>
        </el-tooltip>
        <el-tooltip
          v-for="action in actions"
          :key="action.id"
          :content="action.label"
          placement="bottom"
        >
          <span class="recording-action">
            <el-button
              text
              :icon="action.icon ?? undefined"
              :aria-label="action.label"
              :disabled="action.disabled"
              @click="action.run"
            >
              <span
                v-if="action.id === 'record'"
                class="recording-glyph"
                :class="{ 'recording-glyph-stop': isRecording }"
                aria-hidden="true"
              />
            </el-button>
          </span>
        </el-tooltip>
      </div>
    </template>
    <div class="recording-controls">
      <el-form label-position="top" class="live-filters workbench-query" @submit.prevent>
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
        <el-form-item label="变量">
          <el-select
            :model-value="visiblePoints"
            aria-label="实时变量"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            :disabled="locked"
            @update:model-value="selectPoints"
          >
            <el-option
              v-for="item in analysisPoints"
              :key="item.id"
              :label="item.label"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
      </el-form>
    </div>
    <div class="wave-cards">
      <el-card
        v-for="{ channel, metric, option, samples } in cards"
        :key="channel.id"
        shadow="never"
        class="wave-card"
      >
        <el-button
          v-if="!reviewing && channels.length > 1"
          class="wave-remove"
          size="small"
          type="danger"
          text
          :icon="Minus"
          :disabled="locked"
          :aria-label="'移除' + metric.label"
          @click="removeChannel(channel.point)"
        />
        <WorkbenchChart
          :option="option"
          :label="metric.label + '实时波形'"
          link-time-cursor
          :time-cursor="cursor && {
            at: cursor.at,
            index: samples.findIndex(({ at }) => at === cursor?.at),
            source: channel.id === cursor.channel,
          }"
          @time-cursor="moveCursor(channel.id, $event)"
        />
      </el-card>
      <el-button
        class="wave-add"
        :icon="Plus"
        aria-label="添加通道"
        :disabled="!canAddChannel"
        @click="addChannel"
      />
    </div>
  </WorkbenchPanel>
</template>

<style scoped>
.waveform-panel {
  container-type: inline-size;
}
.recording-actions {
  display: grid;
  grid-template-columns: var(--app-control-height) repeat(4, var(--app-control-height));
  gap: var(--app-space-1);
  align-items: center;
  padding: var(--app-space-1);
  border: 1px solid var(--app-border);
  border-radius: var(--app-control-radius);
  background-color: var(--app-bg-subtle);
}
.recording-actions .el-button,
.recording-status {
  width: var(--app-control-height);
  height: var(--app-control-height);
}
.recording-actions .el-button {
  margin: 0;
  padding: 0;
  font-size: 1rem;
}
.recording-action,
.recording-status {
  display: grid;
  place-items: center;
}
.recording-status {
  position: relative;
  color: var(--app-text-muted);
}
.recording-status-label {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
.recording-status::before,
.recording-glyph {
  display: inline-block;
  border-radius: 50%;
  background: currentColor;
  width: 0.5rem;
  height: 0.5rem;
}
.recording-status::before {
  content: '';
}
.recording-status[data-tone='live'] {
  color: var(--el-color-success);
}
.recording-status[data-tone='recording'],
.el-button:not(.is-disabled) .recording-glyph {
  color: var(--el-color-danger);
}
.recording-glyph-stop {
  border-radius: 0.1rem;
}
@container (max-width: 22rem) {
  .waveform-panel :deep(.workbench-panel-header > .workbench-actions) {
    width: 100%;
  }
}
.live-filters {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-md)), 1fr));
}
.wave-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, var(--app-card-min-width)), 1fr));
  align-items: start;
  gap: var(--app-space-2);
  margin-block: var(--app-space-3);
}
.wave-card {
  position: relative;
  min-width: 0;
  --el-card-padding: var(--app-space-1);
}
.wave-remove {
  position: absolute;
  z-index: 1;
  inset-block-start: var(--app-space-2);
  inset-inline-end: var(--app-space-2);
}
.wave-card :deep(.workbench-chart) {
  height: auto;
  aspect-ratio: 16 / 9;
}
.wave-add {
  justify-self: start;
  width: calc(var(--app-control-height) * 2);
  height: calc(var(--app-control-height) * 2);
  aspect-ratio: 1;
  margin: 0;
}
</style>
