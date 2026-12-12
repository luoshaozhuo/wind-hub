import type { AuditEvent, DataAuditActor, DataAuditScope } from '../stores/auditPreview'

export const dataAuditViews = [
  { label: '全部类型', value: 'all' },
  { label: '数据访问记录', value: '访问' },
  { label: '下载记录', value: '下载' },
  { label: '修改记录', value: '修改' },
] as const
export type DataAuditView = (typeof dataAuditViews)[number]['value']
export const auditActorType = (event: AuditEvent): DataAuditActor => event.actorType ?? '手工'
const excluded = new Set(['打开治理视图', '刷新落库状态', '读取落库状态'])

export function filterDataAudit(
  events: AuditEvent[],
  filter: {
    view: DataAuditView
    scope: DataAuditScope | 'all'
    result: string
    actorType?: DataAuditActor | 'all'
    query: string
  },
) {
  const term = filter.query.trim().toLowerCase()
  return events.filter(
    (event) =>
      event.scope &&
      (event.kind === '访问' || event.kind === '下载' || event.kind === '修改') &&
      !excluded.has(event.action) &&
      (!filter.actorType ||
        filter.actorType === 'all' ||
        auditActorType(event) === filter.actorType) &&
      (filter.view === 'all' || event.kind === filter.view) &&
      (filter.scope === 'all' || event.scope === filter.scope) &&
      (filter.result === 'all' || event.result === filter.result) &&
      [event.id, event.actor, event.action, event.target].some((text) =>
        text.toLowerCase().includes(term),
      ),
  )
}
