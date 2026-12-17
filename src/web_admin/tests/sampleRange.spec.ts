import { describe, expect, it } from 'vitest'
import { rowsInTimeRange, sampleExtent, zoomTimeRange } from '../src/domain/sampleRange'
import type { SampleResult } from '../src/domain/workbench'
import { sampleCsv } from '../src/utils/sampleExport'

const start = Date.parse('2026-12-12T00:00:00.000Z')
const sample = {
  unit: 'kW',
  intervalSeconds: 1,
  filter: {
    deviceId: 'wtg-001',
    pointId: 'power',
    level: 'business',
    startTime: new Date(start).toISOString(),
    endTime: new Date(start + 4000).toISOString(),
  },
  rows: [0, 1, 2, 3, 4].map((i) => ({
    time: new Date(start + i * 1000).toISOString(),
    value: i,
    quality: 'GOOD',
  })),
} satisfies SampleResult

describe('time-series selection', () => {
  it('uses the same inclusive UTC range in preview, record count, and exported CSV', () => {
    const bounds = sampleExtent(sample.rows)!
    const range = zoomTimeRange(bounds, { start: 25, end: 75 })
    expect(range).toEqual({ from: start + 1000, to: start + 3000 })
    const selected = rowsInTimeRange(sample, range)
    expect(selected.rows.map(({ value }) => value)).toEqual([1, 2, 3])
    const csv = sampleCsv(selected)
    expect(csv.split('\r\n')).toHaveLength(4)
    expect(csv).toContain('2026-12-12T00:00:03.000Z')
    expect(csv).not.toContain('2026-12-12T00:00:04.000Z')
    expect(rowsInTimeRange(sample, undefined).rows).toHaveLength(5)
  })
  it('normalizes slider direction, clips overscroll, and handles empty results', () => {
    const bounds = sampleExtent(sample.rows)!
    expect(zoomTimeRange(bounds, { start: 125, end: -10 })).toEqual(bounds)
    expect(sampleExtent([])).toBeUndefined()
    expect(rowsInTimeRange(sample, { from: start + 1, to: start + 2 }).rows).toEqual([])
  })
})
