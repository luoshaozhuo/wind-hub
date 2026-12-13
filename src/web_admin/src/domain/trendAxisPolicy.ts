import type { TimeRange } from './sampleRange'
import type { TurbineTrendSeries } from './turbineScope'

export type TrendAxisMode = 'adaptive' | 'fixed'
export type TrendAxisBounds = { min: number; max: number }
export type TrendAxisRanges = Partial<Record<string, TrendAxisBounds>>
export const trendAxisKey = ({ axisGroup, pointId }: TurbineTrendSeries) => axisGroup ?? pointId

type Card = { id: string; series: readonly TurbineTrendSeries[] }
export function trendAxisExtents(cards: readonly Card[], extent?: TimeRange | null) {
  const byDevice: Record<string, TrendAxisRanges> = {}
  for (const card of cards) {
    const ranges: TrendAxisRanges = {}
    for (const series of card.series) {
      const axis = trendAxisKey(series)
      for (const [at, value] of series.data) {
        if (
          value === null ||
          !Number.isFinite(value) ||
          (extent && (at < extent.from || at > extent.to))
        )
          continue
        const range = (ranges[axis] ??= { min: value, max: value })
        range.min = Math.min(range.min, value)
        range.max = Math.max(range.max, value)
      }
    }
    byDevice[card.id] = ranges
  }
  return byDevice
}

/** Combine same named axes only. In fixed mode the bounds stay stable until the user changes the selected scope. */
export function applyTrendAxisPolicy(
  extents: Readonly<Record<string, TrendAxisRanges>>,
  setups: Readonly<Record<string, TrendAxisRanges>>,
  mode: TrendAxisMode,
  shared: boolean,
): Record<string, TrendAxisRanges> {
  const rangesByDevice: Record<string, TrendAxisRanges> = {}
  const combined: TrendAxisRanges = {}
  const copy = (range: TrendAxisBounds) => ({ ...range })
  const include = (range: TrendAxisBounds, extra: TrendAxisBounds) => {
    range.min = Math.min(range.min, extra.min)
    range.max = Math.max(range.max, extra.max)
  }
  for (const [id, preset] of Object.entries(setups)) {
    const extentsForUnit = extents[id] ?? {}
    const output: TrendAxisRanges = {}
    for (const axis of new Set([...Object.keys(preset), ...Object.keys(extentsForUnit)])) {
      const measured = extentsForUnit[axis]
      const base = preset[axis]
      const range = mode === 'fixed' && base ? copy(base) : measured ? copy(measured) : undefined
      if (!range) continue
      output[axis] = range
      if (shared) {
        const prior = combined[axis]
        if (prior) include(prior, range)
        else combined[axis] = copy(range)
      }
    }
    rangesByDevice[id] = output
  }
  // Expand only degenerate ranges, after merging, so a flat turbine does not alter shared extrema.
  for (const ranges of shared ? [combined] : Object.values(rangesByDevice)) {
    for (const range of Object.values(ranges)) {
      if (!range || range.min !== range.max) continue
      const pad = Math.max(0.01, Math.abs(range.max) * 0.005)
      range.min -= pad
      range.max += pad
    }
  }
  if (shared) for (const id of Object.keys(rangesByDevice)) rangesByDevice[id] = combined
  return rangesByDevice
}
