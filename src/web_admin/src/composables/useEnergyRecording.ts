import { computed, onScopeDispose, ref, shallowRef, watch } from 'vue'
import type { Ref } from 'vue'
import { confirmAction } from './useEditGuard'
import { validRecordingMinutes } from '../domain/waveRecording'

import { unitSignals } from '../domain/energyUnitSignals'
import type { EnergyFrame } from '../domain/energyTelemetry'
export type { EnergyFrame } from '../domain/energyTelemetry'

const commonMetrics = [
  ['active_power', 'kW'],
  ['reactive_power', 'kvar'],
  ['nacelle_wind_speed', 'm/s'],
] as const
const farmMetrics = [
  ...commonMetrics.slice(0, 2),
  ['nacelle_wind_median', 'm/s'],
  ['air_temperature', '°C'],
  ['active_power_command', 'kW'],
  ['reactive_power_command', 'kvar'],
] as const
const unitMetrics = unitSignals.map(({ point, unit }) => [point, unit] as const)
const emptyFrames: EnergyFrame[] = []
type Take = {
  source: string
  frames: EnergyFrame[]
  started: number
  ends: number
  downloaded: boolean
}
const saved = new Map<string, Take>()

export function energyRecordingCsv(
  farm: string,
  frames: readonly EnergyFrame[],
  source = 'mock',
): string {
  const cell = (value: string | number | null | undefined) =>
    '"' + String(value ?? '').replace(/"/g, '""') + '"'
  const row = (values: (string | number | null | undefined)[]) => values.map(cell).join(',')
  const lines = [
    row(['timestamp_utc', 'farm_id', 'scope', 'device_id', 'point_id', 'value', 'unit', 'source']),
  ]
  for (const frame of frames) {
    const time = new Date(frame.at).toISOString()
    const add = (
      scope: string,
      id: string,
      values: readonly (number | null)[],
      metrics: readonly (readonly string[])[],
    ) =>
      metrics.forEach(([point, unit], i) =>
        lines.push(row([time, farm, scope, id, point, values[i], unit, source])),
      )
    if (frame.farm.length) add('farm', '', frame.farm, farmMetrics)
    for (const [id, values] of Object.entries(frame.units))
      add('turbine', id, values, frame.farm.length ? commonMetrics : unitMetrics)
  }
  return '\uFEFF' + lines.join('\r\n')
}

export function useEnergyRecording(
  farm: string,
  frameAt: (at: number) => EnergyFrame | undefined,
  active: Readonly<Ref<boolean>>,
  scope: 'farm' | 'single' = 'farm',
  source: () => string = () => 'mock',
) {
  const key = farm + ':' + scope
  const now = ref(Date.now())
  const paused = ref(false)
  const minutes = ref<number | undefined>(1)
  const take = shallowRef<Take | undefined>(saved.get(key))
  const frames = shallowRef(take.value?.frames ?? emptyFrames)
  const reviewing = ref(Boolean(take.value?.frames.length))
  const recording = ref(false)
  const confirming = ref(false)
  const hasFrames = computed(() => frames.value.length > 0)
  const canStart = computed(
    () =>
      active.value &&
      !paused.value &&
      !recording.value &&
      !confirming.value &&
      validRecordingMinutes(minutes.value),
  )
  let ticker: number | undefined
  let deadline: number | undefined
  let disposed = false

  function capture(at: number) {
    const current = take.value
    if (
      !current ||
      !recording.value ||
      at >= current.ends ||
      at <= (current.frames[current.frames.length - 1]?.at ?? -Infinity)
    )
      return
    const next = frameAt(at)
    if (
      !next ||
      next.at < current.started ||
      next.at >= current.ends ||
      next.at <= (current.frames[current.frames.length - 1]?.at ?? -Infinity) ||
      current.source !== source()
    )
      return
    current.frames.push({
      at: next.at,
      farm: [...next.farm],
      units: Object.fromEntries(
        Object.entries(next.units).map(([id, values]) => [id, [...values]]),
      ),
    })
    frames.value = current.frames.slice()
  }
  function stop() {
    if (!recording.value) return
    if (deadline !== undefined) window.clearTimeout(deadline)
    deadline = undefined
    recording.value = false
    reviewing.value = hasFrames.value
    if (take.value && hasFrames.value) saved.set(key, take.value)
  }
  function tick() {
    if (!active.value) return
    const at = Date.now()
    if (recording.value) {
      if (take.value && at >= take.value.ends) stop()
      else capture(at)
    } else if (!paused.value && !reviewing.value) now.value = at
  }
  async function start() {
    if (!canStart.value) return
    if (hasFrames.value && !take.value?.downloaded) {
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
    const duration = minutes.value
    if (disposed || !canStart.value || !validRecordingMinutes(duration)) return
    const at = Date.now()
    take.value = {
      source: source(),
      frames: [],
      started: at,
      ends: at + duration * 60_000,
      downloaded: false,
    }
    frames.value = take.value.frames
    saved.delete(key)
    reviewing.value = false
    recording.value = true
    capture(at)
    // Restart cadence so the first two ticks always have been one second apart.
    startTicker()
    deadline = window.setTimeout(stop, duration * 60_000)
  }
  function togglePause() {
    if (!active.value || recording.value || reviewing.value || confirming.value) return
    paused.value = !paused.value
    if (!paused.value) tick()
  }
  function toggleReview() {
    if (!active.value || recording.value || !hasFrames.value || confirming.value) return
    reviewing.value = !reviewing.value
    if (!reviewing.value) {
      paused.value = false
      tick()
    }
  }
  function download() {
    const current = take.value
    if (!current || !hasFrames.value || recording.value || confirming.value) return
    const link = document.createElement('a')
    const url = URL.createObjectURL(
      new Blob([energyRecordingCsv(farm, frames.value, current.source)], {
        type: 'text/csv;charset=utf-8',
      }),
    )
    link.href = url
    link.download =
      'wind-hub-energy-' +
      farm +
      '-' +
      scope +
      '-' +
      new Date(current.started).toISOString().replace(/[:.]/g, '-') +
      '.csv'
    link.click()
    current.downloaded = true
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  function stopTicker() {
    if (ticker !== undefined) window.clearInterval(ticker)
    ticker = undefined
  }
  function startTicker() {
    stopTicker()
    ticker = window.setInterval(tick, 1000)
  }
  watch(
    active,
    (enabled) => {
      if (enabled) {
        tick()
        startTicker()
      } else {
        stopTicker()
        stop()
      }
    },
    { immediate: true },
  )
  onScopeDispose(() => {
    disposed = true
    stopTicker()
    stop()
  })

  return {
    now,
    frames,
    reviewing,
    paused,
    recording,
    hasFrames,
    minutes,
    confirming,
    canStart,
    start,
    stop,
    togglePause,
    toggleReview,
    download,
  }
}

/** Shared toolbar contract; each dashboard owns its capture and export implementation. */
export type TrendRecordingControls = Omit<ReturnType<typeof useEnergyRecording>, 'frames' | 'now'>
