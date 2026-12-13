export const waveformWindowMs = 60_000
export type WaveSample = { at: number; value: number | null }
type Signal = 'active_power' | 'reactive_power' | 'grid_frequency'
const profiles = {
  active_power: [1950, 140, 8],
  reactive_power: [185, 29, 2],
  grid_frequency: [50, 0.04, 0.004],
} as const

export function syntheticWave(at: number, signal: Signal, device: string): number {
  const [center, amplitude, ripple] = profiles[signal]
  const phase = Number(device.split('-')[1] ?? 0)
  const seconds = Math.floor(at / 1000)
  const value =
    center +
    (phase * amplitude) / 6 +
    amplitude *
      (Math.sin((seconds % 1309) * 0.19 + phase) * 0.65 + Math.sin((seconds % 353) * 0.73) * 0.24) +
    ripple * Math.sin(seconds * 2.13 + phase)
  return Number(value.toFixed(signal === 'grid_frequency' ? 3 : 1))
}

export function rollingWave(
  existing: WaveSample[],
  at: number,
  signal: Signal,
  device: string,
  initialize = false,
): WaveSample[] {
  const now = Math.floor(at / 1000) * 1000
  const make = (t: number) => ({ at: t, value: syntheticWave(t, signal, device) })
  if (initialize) return Array.from({ length: 60 }, (_, i) => make(now - (59 - i) * 1000))
  const last = existing[existing.length - 1]?.at
  if (last != null && now <= last) return existing
  const retained = existing.filter(({ at: t }) => t > now - waveformWindowMs)
  if (retained.length && last != null && now - last > 1500)
    retained.push({ at: last + 1000, value: null })
  return [...retained, make(now)]
}

/** Bounded live-render timeline; keep native 1 Hz at the live edge. Not used for recorded data. */
export function liveWaveTimes(at: number, minutes: 10 | 30 | 60): number[] {
  const end = Math.floor(at / 1000) * 1000
  const start = end - minutes * 60_000
  const stride = Math.ceil((minutes * 60) / 540) * 1000
  const times = [start]
  for (let t = Math.ceil((start + 1) / stride) * stride; t < end - 60_000; t += stride)
    times.push(t)
  for (let t = end - 60_000; t <= end; t += 1000) times.push(t)
  return times
}
