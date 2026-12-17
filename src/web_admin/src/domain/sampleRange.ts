import type { SampleResult } from './workbench'

export type TimeRange = { from: number; to: number }
export type ZoomSelection = { start: number; end: number }

export function sampleExtent(rows: SampleResult['rows']): TimeRange | undefined {
  let from = Infinity
  let to = -Infinity
  for (const row of rows) {
    const time = Date.parse(row.time)
    if (!Number.isFinite(time)) continue
    from = Math.min(from, time)
    to = Math.max(to, time)
  }
  return Number.isFinite(from) && Number.isFinite(to) ? { from, to } : undefined
}

export function zoomTimeRange(extent: TimeRange, zoom: ZoomSelection): TimeRange {
  const lower = Math.min(zoom.start, zoom.end)
  const upper = Math.max(zoom.start, zoom.end)
  const timeAt = (percent: number) =>
    Math.round(
      extent.from + ((extent.to - extent.from) * Math.min(100, Math.max(0, percent))) / 100,
    )
  return { from: timeAt(lower), to: timeAt(upper) }
}

export function rowsInTimeRange(result: SampleResult, range: TimeRange | undefined): SampleResult {
  if (!range) return result
  return {
    ...result,
    rows: result.rows.filter((row) => {
      const time = Date.parse(row.time)
      return time >= range.from && time <= range.to
    }),
  }
}
