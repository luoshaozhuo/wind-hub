import type { AuditEvent } from '../domain/admin'

function csvCell(input: string) {
  const text =
    /^[=+\-@]/.test(input.normalize('NFKC').replace(/^[\p{Cc} ]+/u, '')) || /^[\t\r\n]/.test(input)
      ? "'" + input
      : input
  return '"' + text.replace(/"/g, '""') + '"'
}

export function serializeAuditCsv(events: AuditEvent[]) {
  return (
    '\uFEFF' +
    [
      ['时间（UTC）', '操作者', '类别', '操作', '对象', '结果', '记录来源'],
      ...events.map((event) => [
        event.at,
        event.actor,
        event.category,
        event.action,
        event.target,
        event.result,
        event.source,
      ]),
    ]
      .map((row) => row.map(csvCell).join(','))
      .join('\r\n')
  )
}

export function downloadAuditCsv(events: AuditEvent[]) {
  if (!events.length) return
  const url = URL.createObjectURL(
    new Blob([serializeAuditCsv(events)], { type: 'text/csv;charset=utf-8' }),
  )
  const link = document.createElement('a')
  link.href = url
  link.download = 'wind-hub-audit-mock-' + new Date().toISOString().slice(0, 10) + '.csv'
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
