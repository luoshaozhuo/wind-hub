<script lang="ts">
type SavedTake = { recording: WaveRecording; stopReason: 'manual' | 'elapsed'; downloaded: boolean }
// Keep one completed take per farm in this app session; no persistence to disk.
const savedTakes = new Map<string, SavedTake>()
</script>

<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { resource } from '../api/resource'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { confirmAction } from '../composables/useEditGuard'
import { analysisDevices, analysisPoints } from '../domain/workbench'

import { workbenchScopeDevices, type TurbineTrendSeries } from '../domain/turbineScope'
import {
  captureFrame,
  downloadRecording,
  validRecordingMinutes,
  newRecording,
  type WavePoint,
  type WaveRecording,
} from '../domain/waveRecording'
import { formatTimestamp } from '../utils/format'
import type { TrendRecordingControls } from '../composables/useEnergyRecording'
import type { EnergyMinutes } from '../domain/energyTelemetry'
import EnergyTrendControls from '../components/workbench/EnergyTrendControls.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import LiveVariableSelect from '../components/workbench/LiveVariableSelect.vue'
import TurbineScopeSelect from '../components/workbench/TurbineScopeSelect.vue'
import TurbineMultiAxisTrend from '../components/workbench/TurbineMultiAxisTrend.vue'
import TurbineObservationToolbar from '../components/workbench/TurbineObservationToolbar.vue'
import { applyTrendAxisPolicy, trendAxisExtents } from '../domain/trendAxisPolicy'
import type { TrendLaneHeight } from '../utils/chartTheme'
import type { TrendAxisMode } from '../domain/trendAxisPolicy'
import TurbineTrendGrid from '../components/workbench/TurbineTrendGrid.vue'
const props = defineProps<{ active: boolean; farm: string }>()
const savedTake = savedTakes.get(props.farm)
const scope = ref<string>(savedTake?.recording.device ?? analysisDevices[0])
const points = ref<WavePoint[]>([
  ...(savedTake?.recording.points ?? analysisPoints.map(({ id }) => id)),
])
const paused = ref(false)
const cursor = ref<{ source: string; at: number }>()
function moveCursor(source: string, at?: number) {
  if (at !== undefined) {
    if (cursor.value?.source !== source || cursor.value.at !== at) cursor.value = { source, at }
  } else if (cursor.value?.source === source) cursor.value = undefined
}
const columns = ref(2)
const laneHeight = ref<TrendLaneHeight>('standard')
const mode = ref<TrendAxisMode>('adaptive')
const shared = ref(false)
const overlays = ref<string[]>([])
const fixedPresets = {
  active_power: { min: 0, max: 3000 },
  reactive_power: { min: -1000, max: 1000 },
  grid_frequency: { min: 45, max: 55 },
}
const duration = ref<number | undefined>(1)
const displayMinutes = ref<EnergyMinutes>(10)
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
    !!live.data.value?.frames.length &&
    !live.isError.value &&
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
let deadlineTimer: number | undefined
const filter = computed(() => ({
  farm: props.farm,
  devices: workbenchScopeDevices(scope.value),
  points: points.value,
  minutes: displayMinutes.value,
}))
const live = useQuery({
  queryKey: computed(() => ['wave', filter.value]),
  enabled: computed(
    () =>
      props.active &&
      !paused.value &&
      !review.value &&
      !!filter.value.devices.length &&
      !!points.value.length,
  ),
  queryFn: async ({ signal }) => {
    const selected = filter.value
    const result = await resource<{ source: string; frames: WaveRecording['frames'] }>(
      'exploration/live',
      selected,
      signal,
    )
    if (
      !result.source ||
      !Array.isArray(result.frames) ||
      result.frames.some(
        (frame, i) =>
          !Number.isFinite(frame.at) ||
          (i > 0 && frame.at <= result.frames[i - 1].at) ||
          !Array.isArray(frame.values) ||
          frame.values.length !== selected.devices.length * selected.points.length ||
          !frame.values.every(Number.isFinite),
      )
    )
      throw Error('波形数据格式异常')
    return result
  },
  refetchInterval: 1000,
  retry: false,
  gcTime: 0,
})
const samples = computed(() => live.data.value?.frames ?? [])
const liveAt = computed(() => samples.value[samples.value.length - 1]?.at ?? Date.now())
watch(samples, (incoming) => {
  const take = recording.value
  if (!take || !isRecording.value) return
  if (take.source !== live.data.value?.source) {
    finishRecording()
    return
  }
  for (const { at, values } of incoming) captureFrame(take, at, values)
})
function selectPoints(values: readonly WavePoint[]) {
  if (locked.value) return
  points.value = analysisPoints.map(({ id }) => id).filter((id) => values.includes(id))
}
async function beginRecording() {
  if (!canStart.value) return
  if (frames.value && !downloaded.value) {
    confirming.value = true
    try {
      await confirmAction('上一段录波尚未下载，开始新录波将替换它。', '开始新录波', {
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
    live.data.value?.source,
  )
  stopReason.value = 'manual'
  deadlineTimer = window.setTimeout(() => finishRecording('elapsed'), minutes * 60_000)
  review.value = false
  downloaded.value = false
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
}
function exportTake() {
  if (!recording.value || isRecording.value || !frames.value || confirming.value) return
  downloadRecording(recording.value)
  downloaded.value = true
}
watch([scope, points, displayMinutes], () => {
  cursor.value = undefined
})
watch([() => props.active, paused, review], ([enabled]) => {
  cursor.value = undefined
  if (!enabled) finishRecording()
})
onBeforeUnmount(() => {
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
  if (!take) return { from: liveAt.value - displayMinutes.value * 60_000, to: liveAt.value }
  return {
    from: take.startedAt,
    to: Math.max(take.startedAt + 1000, take.frames[take.frames.length - 1]?.at ?? take.startedAt),
  }
})

const buildCards = (fullResolution: boolean) => {
  const take = reviewing.value ? recording.value : undefined
  const ids = take ? (take.devices ?? [take.device]) : workbenchScopeDevices(scope.value)
  const current = visiblePoints.value
  const stride = take ? Math.max(1, Math.ceil(take.frames.length / 700)) : 1
  const drawable =
    fullResolution || stride === 1
      ? take?.frames
      : take?.frames.filter((_, i) => i % stride === 0 || i >= take.frames.length - 60)
  return ids.map((id, deviceIndex) => ({
    id,
    series: current.map((pointId, pointIndex): TurbineTrendSeries => {
      const unit = analysisPoints.find(({ id }) => id === pointId)?.unit ?? ''
      const data: [number, number | null][] = drawable
        ? drawable.map(({ at, values }) => [
            at,
            values[deviceIndex * current.length + pointIndex] ?? null,
          ])
        : samples.value.map(({ at, values }) => [
            at,
            values[deviceIndex * current.length + pointIndex] ?? null,
          ])
      return { pointId, unit, data }
    }),
  }))
}
const cards = computed(() => buildCards(false))
const axisRanges = computed(() => {
  const presets = Object.fromEntries(cards.value.map(({ id }) => [id, fixedPresets]))
  if (mode.value === 'fixed') return applyTrendAxisPolicy({}, presets, mode.value, shared.value)
  const source =
    reviewing.value && (recording.value?.frames.length ?? 0) > 700 ? buildCards(true) : cards.value
  return applyTrendAxisPolicy(
    trendAxisExtents(source, extent.value),
    presets,
    mode.value,
    shared.value,
  )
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
const controls: TrendRecordingControls = {
  minutes: duration,
  recording: isRecording,
  reviewing: review,
  paused,
  confirming,
  canStart,
  hasFrames: computed(() => frames.value > 0),
  start: beginRecording,
  stop: () => finishRecording(),
  togglePause: () => {
    if (!locked.value) paused.value = !paused.value
  },
  download: exportTake,
  toggleReview: () => {
    if (review.value) returnToLive()
    else review.value = true
  },
}
</script>

<template>
  <WorkbenchPanel compact title="实时波形" hide-header class="waveform-panel">
    <p v-if="live.isError.value && !review" role="alert" class="app-caption">
      波形更新失败，正在重试。{{ live.error.value?.message }}
    </p>
    <p v-else-if="!review && live.data.value && !samples.length" class="app-caption">
      当前选择暂无采样数据
    </p>
    <EnergyTrendControls
      v-model:minutes="displayMinutes"
      :controls="controls"
      :status-hint="statusTooltip"
    />
    <div class="recording-controls">
      <TurbineObservationToolbar
        v-model:columns="columns"
        v-model:mode="mode"
        v-model:lane-height="laneHeight"
        v-model:shared="shared"
        v-model:overlays="overlays"
      >
        <template #scope>
          <TurbineScopeSelect
            :model-value="reviewing ? recording?.device : scope"
            :disabled="locked"
            @update:model-value="scope = $event"
          />
        </template>
        <template #variables>
          <LiveVariableSelect
            :model-value="visiblePoints"
            :disabled="locked"
            @update:model-value="selectPoints"
          />
        </template>
      </TurbineObservationToolbar>
    </div>
    <TurbineTrendGrid :columns="columns">
      <TurbineMultiAxisTrend
        v-for="{ id, series } in cards"
        :key="id"
        :device="id"
        :series="series"
        :extent="extent"
        :axis-ranges="axisRanges[id]"
        :lane-height="laneHeight"
        :show-maximum="overlays.includes('maximum')"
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
.recording-controls {
  margin-block-start: var(--app-space-3);
}
</style>
