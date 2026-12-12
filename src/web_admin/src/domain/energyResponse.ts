import type { EnergyFeedback } from './workbench'
import { energyResponseSeconds, sampleEnergyFrame } from './energyTelemetry'
import type { EnergyTelemetry } from './energyTelemetry'

export function energyResponse(
  telemetry: EnergyTelemetry,
  feedback: EnergyFeedback,
  observedAt: number,
) {
  if (feedback.status === 'blocked') return { state: 'blocked' } as const
  const command = telemetry.changes.find(
    ({ channel, issued, frame }) =>
      issued && channel === feedback.channel && frame.at === feedback.at,
  )
  const index = feedback.channel === 'P' ? 0 : 1
  const start = command?.before?.farm[index]
  if (start == null) return { state: 'not-available' } as const
  const end = feedback.at + energyResponseSeconds * 1000
  if (observedAt < end) return { state: 'sampling' } as const
  const interrupted = telemetry.changes.some(
    ({ channel, frame }) =>
      frame.at > feedback.at &&
      frame.at <= end &&
      (channel === 'clear' || channel === feedback.channel),
  )
  if (interrupted) return { state: 'not-available' } as const
  const values = Array.from(
    { length: energyResponseSeconds + 1 },
    (_, i) => sampleEnergyFrame(telemetry, feedback.at + i * 1000).farm[index],
  )
  if (values.some((value) => value == null)) return { state: 'not-available' } as const
  const samples = values as number[]
  const target = feedback.target
  const step = target - start
  const steadyError = target - samples[samples.length - 1]!
  if (Math.abs(step) < 0.1)
    return { state: 'steady', rise: null, overshoot: null, settling: null, steadyError } as const
  function crossing(threshold: number) {
    const normalized = samples.map((value) => (value - start!) / step)
    const n = normalized.findIndex((value) => value >= threshold)
    if (n < 0) return null
    if (n === 0) return 0
    const before = normalized[n - 1]!
    return n - 1 + (threshold - before) / (normalized[n]! - before)
  }
  const t10 = crossing(0.1),
    t90 = crossing(0.9)
  const overshoot = Math.max(0, ...samples.map((value) => (value - target) / step)) * 100
  const tolerance = Math.abs(step) * 0.02
  const settlingIndex = samples.findIndex(
    (_, i) =>
      samples.length - i >= 4 &&
      samples.slice(i).every((value) => Math.abs(value - target) <= tolerance),
  )
  return {
    state: 'steady',
    rise: t10 === null || t90 === null ? null : t90 - t10,
    overshoot,
    settling: settlingIndex < 0 ? null : settlingIndex,
    steadyError,
  } as const
}
