import { maxHistoryExportRows, type HistoryExport } from '../domain/historyData'

const cell = (value: unknown) => '"' + String(value ?? '').replace(/"/g, '""') + '"'

export function historyCsv(result: HistoryExport) {
  const actual = result.series.reduce((sum, series) => sum + series.rows.length, 0)
  if (actual === 0 || actual !== result.rowCount || actual > maxHistoryExportRows)
    throw Error('当前结果无法导出：无记录、数据不完整或超过 50,000 条。')
  const lines = ['timestamp_utc,device_id,point_id,value,unit,quality']
  const resultSeries = result.series
  const maxSamples = Math.max(...resultSeries.map((series) => series.rows.length))
  for (let i = 0; i < maxSamples; i++) {
    for (const series of resultSeries) {
      const row = series.rows[i]
      if (row)
        lines.push(
          [row.time, series.deviceId, series.pointId, row.value, series.unit, row.quality]
            .map(cell)
            .join(','),
        )
    }
  }
  return '\uFEFF' + lines.join('\r\n')
}

export function downloadHistoryCsv(result: HistoryExport) {
  const url = URL.createObjectURL(
    new Blob([historyCsv(result)], { type: 'text/csv;charset=utf-8' }),
  )
  const link = document.createElement('a')
  link.href = url
  link.download =
    'wind-hub-history-' + (result.filter.deviceIds ?? [result.filter.deviceId]).join('_') + '.csv'
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
