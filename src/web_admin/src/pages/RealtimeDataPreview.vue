<script lang="ts">
type SavedTake = { recording: WaveRecording; stopReason: 'manual' | 'elapsed'; downloaded: boolean }
// Keep one completed take per farm in this app session; no persistence to disk.
const savedTakes = new Map<string, SavedTake>()
</script>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ElMessageBox } from 'element-plus'
import { Download, RefreshLeft, VideoPause, VideoPlay, View } from '@element-plus/icons-vue'
import { analysisDevices, analysisPoints } from '../domain/workbench'
import { rollingWave, syntheticWave, waveformWindowMs } from '../mocks/realtimeWaveform'
import { workbenchScopeDevices, type TurbineTrendSeries } from '../domain/turbineScope'
import {
  captureFrame,
  downloadRecording,
  maxRecordingMinutes,
  validRecordingMinutes,
  newRecording,
  type WavePoint,
  type WaveRecording,
} from '../domain/waveRecording'
import { formatTimestamp } from '../utils/format'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import TurbineScopeSelect from '../components/workbench/TurbineScopeSelect.vue'
import TurbineMultiAxisTrend from '../components/workbench/TurbineMultiAxisTrend.vue'
import TurbineTrendGrid from '../components/workbench/TurbineTrendGrid.vue'
const props = defineProps<{ active: boolean; farm: string }>()
const savedTake = savedTakes.get(props.farm)
const scope = ref<string>(savedTake?.recording.device ?? analysisDevices[0])
const points = ref<WavePoint[]>([...(savedTake?.recording.points ?? [analysisPoints[0].id])])
const paused = ref(false)
const cursor = ref<{ source: string; at: number }>()
function moveCursor(source: string, at?: number) {
  if (at !== undefined) {
    if (cursor.value?.source !== source || cursor.value.at !== at) cursor.value = { source, at }
  } else if (cursor.value?.source === source) cursor.value = undefined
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
    workbenchScopeDevices(scope.value).length > 0 &&
    points.value.length > 0 &&
    validRecordingMinutes(duration.value),
)
const visiblePoints = computed(() =>
  reviewing.value ? (recording.value?.points ?? []) : points.value,
)
const isRecording = computed(() => recording.value?.endedAt === null)
const frames = computed(() => recording.value?.frames.length ?? 0)
let timer: number | undefined
let deadlineTimer: number | undefined
const second = (at: number) => Math.floor(at / 1000) * 1000
const liveAt = ref(second(Date.now()))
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
      (take.devices ?? [take.device]).flatMap((id) =>
        take.points.map((point) => syntheticWave(at, point, id)),
      ),
    )
  } else if (!review.value) liveAt.value = at
}
function selectPoints(values: WavePoint[]) {
  if (locked.value) return
  points.value = analysisPoints.map(({ id }) => id).filter((id) => values.includes(id))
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
  recording.value = newRecording(
    scope.value,
    points.value,
    at,
    minutes,
    workbenchScopeDevices(scope.value),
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
  liveAt.value = second(Date.now())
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
watch([scope, points], () => {
  cursor.value = undefined
})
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

const extent = computed(() => {
  const take = reviewing.value ? recording.value : undefined
  if (!take) return { from: liveAt.value - waveformWindowMs, to: liveAt.value }
  return {
    from: take.startedAt,
    to: Math.max(take.startedAt + 1000, take.frames[take.frames.length - 1]?.at ?? take.startedAt),
  }
})
const cards = computed(() => {
  const take = reviewing.value ? recording.value : undefined
  const ids = take ? (take.devices ?? [take.device]) : workbenchScopeDevices(scope.value)
  const current = visiblePoints.value
  const stride = take ? Math.max(1, Math.ceil(take.frames.length / 700)) : 1
  const drawable = take?.frames.filter((_, i) => i % stride === 0 || i >= take.frames.length - 60)
  return ids.map((id, deviceIndex) => ({
    id,
    series: current.map((pointId, pointIndex): TurbineTrendSeries => {
      const unit = analysisPoints.find(({ id }) => id === pointId)?.unit ?? ''
      const data: [number, number | null][] = drawable
        ? drawable.map(({ at, values }) => [
            at,
            values[deviceIndex * current.length + pointIndex] ?? null,
          ])
        : rollingWave([], liveAt.value, pointId, id, true).map(({ at, value }) => [at, value])
      return { pointId, unit, data }
    }),
  }))
})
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
        <el-form-item label="机组或分组">
          <TurbineScopeSelect
            :model-value="reviewing ? recording?.device : scope"
            :disabled="locked"
            @update:model-value="scope = $event"
          />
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
    <TurbineTrendGrid>
      <TurbineMultiAxisTrend
        v-for="{ id, series } in cards"
        :key="id"
        :device="id"
        :series="series"
        :extent="extent"
        :preference="farm + ':live'"
        :zoom="review"
        :cursor="cursor"
        @time-cursor="moveCursor(id, $event)"
      />
    </TurbineTrendGrid>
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
</style>
