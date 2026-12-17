import { energyUnitTargetLimits } from './workbench'
import type { EnergyFrame } from './energyTelemetry'
import { unitSignals } from './energyUnitSignals'
import type { EnergyUnitSignal } from './energyUnitSignals'

const ranges = {
  measuredKw: [energyUnitTargetLimits.P.max, 500],
  measuredKvar: [energyUnitTargetLimits.Q.max, 250],
  nacelleWindSpeed: [12, 2],
  pitch: [90, 10],
  yaw: [360, 30],
  frequency: [50, 1],
  limit: [energyUnitTargetLimits.P.max, 500],
  running: [1, 1],
} as const

type Axis = keyof typeof ranges
type Bounds = { min: number; max: number }

export function energyUnitAxisRanges(
  frames: readonly EnergyFrame[],
  devices: readonly { id: string; ratedKw?: number }[],
  signals: readonly EnergyUnitSignal[],
): Partial<Record<string, Bounds>> {
  let rated = 0
  for (const { ratedKw } of devices)
    if (ratedKw && Number.isFinite(ratedKw)) rated = Math.max(rated, ratedKw)
  const bounds: Partial<Record<string, Bounds>> = {}
  const channels = unitSignals.flatMap((metric, index) => {
    if (!signals.includes(metric.key)) return []
    const axis: Axis = 'axisGroup' in metric ? metric.axisGroup : metric.key
    const [max, step] = ranges[axis]
    const bound = (bounds[axis] ??= {
      min: 0,
      max: (axis === 'measuredKw' || axis === 'limit') && rated > 0 ? rated : max,
    })
    return [{ index, bound, step }]
  })
  for (const { units } of frames) {
    for (const { id } of devices) {
      const row = units[id]
      if (!row) continue
      for (const { index, bound, step } of channels) {
        const value = row[index]
        if (value == null || !Number.isFinite(value)) continue
        if (value < bound.min) bound.min = Math.floor(value / step) * step
        if (value > bound.max) bound.max = Math.ceil(value / step) * step
      }
    }
  }
  return bounds
}

export function observedTrendMax(
  samples: readonly (readonly [number, number | null])[],
  extent?: { from: number; to: number } | null,
): number | undefined {
  let max: number | undefined
  for (const [at, value] of samples) {
    if (
      value == null ||
      !Number.isFinite(value) ||
      (extent && (at < extent.from || at > extent.to))
    )
      continue
    max = max === undefined ? value : Math.max(max, value)
  }
  return max
}
