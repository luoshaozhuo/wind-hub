import type { EnergyFeedback } from './workbench'
import { energyResponseSeconds, sampleEnergyFrame } from './energyTelemetry'
import type { EnergyTelemetry } from './energyTelemetry'

export function energyResponse(
  telemetry: EnergyTelemetry,
  feedback: EnergyFeedback,
  observedAt: number,
  device?: string,
) {
  if (observedAt < feedback.at) return { state: 'not-available' } as const
  if (feedback.status === 'blocked') return { state: 'blocked' } as const
  const command = telemetry.changes.find(
    ({ channel, issued, frame, manualUnitTarget, devices }) =>
      channel === feedback.channel &&
      frame.at === feedback.at &&
      (device ? manualUnitTarget !== undefined && devices?.includes(device) : issued),
  )
  const index = feedback.channel === 'P' ? 0 : 1
  const reading = (frame?: ReturnType<typeof sampleEnergyFrame>) =>
    device ? frame?.units[device]?.[index] : frame?.farm[index]
  const start = reading(command?.before)
  if (start == null) return { state: 'not-available' } as const
  const available = Math.max(
    0,
    Math.min(energyResponseSeconds, Math.floor((observedAt - feedback.at) / 1000)),
  )
  const interruption = telemetry.changes.find(
    ({ channel, frame, devices }) =>
      frame.at > feedback.at &&
      frame.at <= feedback.at + available * 1000 &&
      (device
        ? channel === feedback.channel && devices?.includes(device)
        : channel === 'clear' || channel === feedback.channel),
  )
  const usable = interruption
    ? Math.ceil((interruption.frame.at - feedback.at) / 1000) - 1
    : available
  const values = Array.from({ length: usable + 1 }, (_, i) =>
    reading(sampleEnergyFrame(telemetry, feedback.at + i * 1000)),
  )
  if (values.some((value) => value == null)) return { state: 'not-available' } as const
  const full = values as number[]
  // A limited command can still have a measurable transition to its attainable output.
  const endpoint = feedback.status === 'limited' ? feedback.actual : feedback.target
  const step = endpoint - start
  if (Math.abs(step) < 0.1)
    return { state: 'no-step', steadyError: feedback.target - full[full.length - 1]! } as const
  const tolerance = Math.abs(step) * 0.02
  // At least three seconds in band (four consecutive observations).
  const settlingIndex = full.findIndex(
    (_, i) =>
      i + 3 < full.length &&
      full.slice(i, i + 4).every((value) => Math.abs(value - endpoint) <= tolerance),
  )
  if (interruption && settlingIndex < 0) return { state: 'not-available' } as const
  const samples = settlingIndex < 0 ? full : full.slice(0, settlingIndex + 4)
  const steadyError = feedback.target - samples[samples.length - 1]!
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
  const overshoot = Math.max(0, ...samples.map((value) => (value - endpoint) / step)) * 100
  const state =
    settlingIndex >= 0 ? 'steady' : available >= energyResponseSeconds ? 'timed-out' : 'sampling'
  return {
    state,
    rise: t10 === null || t90 === null ? null : t90 - t10,
    overshoot,
    settling: settlingIndex < 0 ? null : settlingIndex + 3,
    riseElapsed: t10 === null ? null : (t90 ?? samples.length - 1) - t10,
    steadyError,
    elapsed: samples.length - 1,
  } as const
}

export function latestUnitFeedback(
  telemetry: EnergyTelemetry,
  device: string,
  observedAt: number,
): EnergyFeedback | undefined {
  for (let i = telemetry.changes.length - 1; i >= 0; i--) {
    const { channel, frame, manualUnitTarget, devices } = telemetry.changes[i]!
    if (
      manualUnitTarget !== undefined &&
      frame.at <= observedAt &&
      (channel === 'P' || channel === 'Q') &&
      devices?.includes(device)
    )
      return {
        status: 'applied',
        target: manualUnitTarget,
        actual: manualUnitTarget,
        units: 1,
        at: frame.at,
        channel,
      }
  }
}
