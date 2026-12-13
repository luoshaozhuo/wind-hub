import { energyUnitTargetLimits } from './workbench'
import type { EnergyFrame } from './energyTelemetry'

const ranges = [
  { ...energyUnitTargetLimits.P, step: 500 },
  { ...energyUnitTargetLimits.Q, step: 250 },
  { min: 0, max: 12, step: 2 },
] as const

export function energyUnitAxisRanges(frames: readonly EnergyFrame[], ids: readonly string[]) {
  const bounds = ranges.map(({ min, max }) => ({ min: Number(min), max: Number(max) }))
  for (const { units } of frames) {
    for (const id of ids) {
      const row = units[id]
      if (!row) continue
      ranges.forEach(({ step }, i) => {
        const value = row[i]
        if (value == null || !Number.isFinite(value)) return
        const range = bounds[i]!
        if (value < range.min) range.min = Math.floor(value / step) * step
        if (value > range.max) range.max = Math.ceil(value / step) * step
      })
    }
  }
  return bounds
}
