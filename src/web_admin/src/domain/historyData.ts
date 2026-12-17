import { analysisPoints, type Sample } from './workbench'
import { workbenchTurbines } from './turbineScope'
import type { TimeRange } from './sampleRange'

export const maxHistoryExportRows = 50_000
const second = 1000
const maxMockQueryTime = 24 * 3600 * second
const previewCardSize = 240
export type HistoryFilter = {
  farm: string
  deviceId: string
  deviceIds?: string[]
  pointIds: string[]
  startTime: string
  endTime: string
}

export type HistorySeries = { deviceId: string; pointId: string; unit: string; rows: Sample[] }
export type HistoryPreview = {
  filter: HistoryFilter
  extent: TimeRange | null
  rowCount: number
  series: HistorySeries[]
}
export type HistoryExport = {
  filter: HistoryFilter
  rowCount: number
  series: HistorySeries[]
}

function targetDevices(filter: HistoryFilter) {
  return filter.deviceIds ?? [filter.deviceId]
}

function validate(filter: HistoryFilter) {
  if (
    !filter ||
    typeof filter.farm !== 'string' ||
    !filter.farm ||
    !Array.isArray(targetDevices(filter)) ||
    !targetDevices(filter).length ||
    targetDevices(filter)[0] !== filter.deviceId ||
    new Set(targetDevices(filter)).size !== targetDevices(filter).length ||
    !targetDevices(filter).every((device) => workbenchTurbines.some((id) => id === device)) ||
    !Array.isArray(filter.pointIds) ||
    !filter.pointIds.length ||
    new Set(filter.pointIds).size !== filter.pointIds.length ||
    !filter.pointIds.every((id) => analysisPoints.some((point) => point.id === id))
  )
    throw Error('请选择当前风场的设备和测点。')
  const start = Date.parse(filter.startTime)
  const end = Date.parse(filter.endTime)
  if (
    !Number.isFinite(start) ||
    !Number.isFinite(end) ||
    start >= end ||
    end - start > maxMockQueryTime
  )
    throw Error('请选择结束晚于开始且不超过 24 小时的时间段。')
  const first = Math.ceil(start / second) * second
  const last = (Math.ceil(end / second) - 1) * second
  return first <= last ? { from: first, to: last } : null
}

/** The query uses [start, end); the chart selection is inclusive of millisecond endpoints. */
function selectedExtent(extent: TimeRange | null, range?: TimeRange): TimeRange | null {
  if (!extent || !range) return extent
  if (!Number.isFinite(range.from) || !Number.isFinite(range.to) || range.from > range.to)
    throw Error('选定的导出时间范围无效。')
  const first = Math.max(extent.from, Math.ceil(range.from / second) * second)
  const last = Math.min(extent.to, Math.floor(range.to / second) * second)
  return first <= last ? { from: first, to: last } : null
}
const samplesIn = (extent: TimeRange | null) =>
  extent ? 1 + (extent.to - extent.from) / second : 0

export function selectedRowCount(extent: TimeRange | null, pointCount: number, range?: TimeRange) {
  return samplesIn(selectedExtent(extent, range)) * pointCount
}

function previewIndices(count: number) {
  const shown = Math.min(count, previewCardSize)
  return Array.from({ length: shown }, (_, i) =>
    shown === 1 ? 0 : Math.round((i * (count - 1)) / (shown - 1)),
  )
}
function makeSeries(filter: HistoryFilter, extent: TimeRange | null, indices: number[]) {
  return targetDevices(filter).flatMap((deviceId) =>
    filter.pointIds.map((pointId): HistorySeries => {
      const deviceIndex = workbenchTurbines.findIndex((id) => id === deviceId)
      const point = analysisPoints.find((p) => p.id === pointId)!
      return {
        deviceId,
        pointId,
        unit: point.unit,
        rows: extent
          ? indices.map((i) => {
              const time = extent.from + i * second
              const wave = Math.sin(time / 33_000 + deviceIndex)
              const value =
                pointId === 'active_power'
                  ? 1720 + wave * 85 + 45 * deviceIndex
                  : pointId === 'reactive_power'
                    ? 60 + wave * 16
                    : 50 + wave * 0.08
              return {
                time: new Date(time).toISOString(),
                value: Number(value.toFixed(2)),
                quality: (time / second) % 23 === 0 ? 'UNCERTAIN' : 'GOOD',
              }
            })
          : [],
      }
    }),
  )
}

/** Preview-only fixture, never used as the source of downloaded rows. */
export function mockHistoryPreview(filter: HistoryFilter, hasHistory: boolean): HistoryPreview {
  const extent = validate(filter)
  const available = hasHistory ? extent : null
  const count = samplesIn(available)
  return {
    filter,
    extent: available,
    rowCount: count * filter.pointIds.length * targetDevices(filter).length,
    series: makeSeries(filter, available, previewIndices(count)),
  }
}

export function mockHistoryExport(
  filter: HistoryFilter,
  range: TimeRange | undefined,
  hasHistory: boolean,
): HistoryExport {
  const extent = validate(filter)
  const selected = selectedExtent(hasHistory ? extent : null, range)
  const perPoint = samplesIn(selected)
  const rowCount = perPoint * filter.pointIds.length * targetDevices(filter).length
  if (rowCount > maxHistoryExportRows) throw Error('本次超过 50,000 条，请缩小时间范围或减少测点。')
  return {
    filter,
    rowCount,
    series: makeSeries(
      filter,
      selected,
      Array.from({ length: perPoint }, (_, i) => i),
    ),
  }
}
