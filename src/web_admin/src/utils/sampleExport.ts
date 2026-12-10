import type { SampleResult } from '../domain/workbench'

/** The files describe the returned preview, not a full-resolution server export. */
export function sampleCsv(result: SampleResult): string {
  const { filter, rows, unit } = result
  const cell = (value: unknown) => `"${String(value ?? '').replace(/"/g, '""')}"`
  return (
    '\uFEFF' +
    [
      ['timestamp_utc', 'device_id', 'point_id', 'data_level', 'value', 'unit', 'quality'],
      ...rows.map((row) => [
        row.time,
        filter.deviceId,
        filter.pointId,
        filter.level,
        row.value,
        unit,
        row.quality,
      ]),
    ]
      .map((row) => row.map(cell).join(','))
      .join('\r\n')
  )
}

export function downloadSampleCsv(result: SampleResult) {
  const url = URL.createObjectURL(new Blob([sampleCsv(result)], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `wind-hub-preview-${result.filter.deviceId}-${result.filter.pointId}.csv`
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
