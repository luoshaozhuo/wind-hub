import type { AuditEvent, DataAuditScope } from '../stores/auditPreview'

export const dataAuditViews = [
  { label: '数据访问记录', value: '访问' },
  { label: '修改记录', value: '修改' },
  { label: '操作追溯', value: 'all' },
] as const
export type DataAuditView = (typeof dataAuditViews)[number]['value']

export function filterDataAudit(
  events: AuditEvent[],
  filter: {
    view: DataAuditView
    scope: DataAuditScope | 'all'
    result: string
    query: string
  },
) {
  const term = filter.query.trim().toLowerCase()
  return events.filter(
    (event) =>
      event.scope &&
      (filter.view === 'all' || event.kind === filter.view) &&
      (filter.scope === 'all' || event.scope === filter.scope) &&
      (filter.result === 'all' || event.result === filter.result) &&
      [event.id, event.actor, event.action, event.target].some((text) =>
        text.toLowerCase().includes(term),
      ),
  )
}
