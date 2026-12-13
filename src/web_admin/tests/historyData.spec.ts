import { describe, expect, it } from 'vitest'
import {
  mockHistoryExport,
  mockHistoryPreview,
  selectedRowCount,
  type HistoryFilter,
} from '../src/domain/historyData'
import { historyCsv } from '../src/utils/historyCsv'

const from = Date.parse('2026-12-12T00:00:00Z')
const filter = (span: number, pointIds = ['active_power', 'grid_frequency']): HistoryFilter => ({
  farm: 'qa-farm',
  deviceId: 'WTG-01',
  pointIds,
  startTime: new Date(from).toISOString(),
  endTime: new Date(from + span * 1000).toISOString(),
})
describe('multi-point history selection and download', () => {
  it('shows one preview per selected point while exporting full-resolution rows in the selected millisecond bounds', () => {
    const q = filter(500)
    const preview = mockHistoryPreview(q, true)
    expect(preview.series.map(({ pointId, rows }) => [pointId, rows.length])).toEqual([
      ['active_power', 240],
      ['grid_frequency', 240],
    ])
    expect(preview.rowCount).toBe(1000)
    const range = { from: from + 6001, to: from + 15000 }
    expect(selectedRowCount(preview.extent, 2, range)).toBe(18)
    const report = mockHistoryExport(q, range, true)
    expect(report.rowCount).toBe(18)
    expect(report.series[0]?.rows[0]?.time).toBe('2026-12-12T00:00:07.000Z')
    expect(report.series[0]?.rows.at(-1)?.time).toBe('2026-12-12T00:00:15.000Z')
    expect(historyCsv(report).split('\r\n')).toHaveLength(19)
    expect(mockHistoryExport(q, undefined, true).series[0]?.rows.at(-1)?.time).toBe(
      '2026-12-12T00:08:19.000Z',
    )
  })
  it('allows exactly 50,000 rows across all points, blocks 50,002, and does not return example rows for an empty farm', () => {
    expect(mockHistoryExport(filter(25_000), undefined, true).rowCount).toBe(50_000)
    expect(mockHistoryPreview(filter(25_001), true).rowCount).toBe(50_002)
    expect(() => mockHistoryExport(filter(25_001), undefined, true)).toThrow('50,000')
    expect(mockHistoryExport(filter(25_001), { from, to: from + 24_999_000 }, true).rowCount).toBe(
      50_000,
    )
    expect(mockHistoryPreview(filter(500), false).rowCount).toBe(0)
    expect(() => historyCsv(mockHistoryExport(filter(500), undefined, false))).toThrow('无记录')
  })
})

it('queries and exports one series per device and variable under a single group cap', () => {
  const devices = ['WTG-01', 'WTG-02']
  const group = { ...filter(4), deviceIds: devices }
  const preview = mockHistoryPreview(group, true)
  expect(preview.rowCount).toBe(16)
  expect(preview.series.map(({ deviceId }) => deviceId)).toEqual([
    'WTG-01',
    'WTG-01',
    'WTG-02',
    'WTG-02',
  ])
  const csv = historyCsv(mockHistoryExport(group, undefined, true))
  for (const id of devices) expect(csv.split('"' + id + '"')).toHaveLength(9)
  expect(() =>
    mockHistoryExport({ ...filter(12501), deviceIds: devices }, undefined, true),
  ).toThrow('50,000')
})
