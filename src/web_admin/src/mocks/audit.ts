import { http, HttpResponse } from 'msw'
import { authorize, failure, once, sessionHeaders } from './authorization'
import { paginate } from './pagination'
import { useAuditPreview } from '../stores/auditPreview'
import { useAccountPreview } from '../stores/accountPreview'
import { serializeAuditCsv } from '../utils/auditExport'
import type { AuditEvent } from '../domain/admin'

const root = '*/api/v1/audit'
const admins = ['管理员']
const reports = new Map<string, { owner: string; session: string; expires: number; csv: string }>()
async function prepare(request: Request) {
  const { ids, format } = (await request.json()) as { ids: string[]; format: string }
  const audit = useAuditPreview()
  if (
    format !== 'csv' ||
    !Array.isArray(ids) ||
    !ids.length ||
    ids.length > audit.events.length ||
    new Set(ids).size !== ids.length
  )
    return failure('请选择有效的审计记录。')
  const byId = new Map(audit.events.map((e) => [e.id, e]))
  const rows: AuditEvent[] = []
  for (const id of ids) {
    const row = byId.get(id)
    if (!row) return failure('审计范围已变化，请刷新。', 409, 'SNAPSHOT_CONFLICT')
    rows.push(row)
  }
  const csv = serializeAuditCsv(rows)
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(csv))
  const sha256 = Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('')
  const user = useAccountPreview().current!
  const now = Date.now()
  for (const [id, report] of reports) if (report.expires <= now) reports.delete(id)
  const id = crypto.randomUUID()
  const expires = now + 300000
  reports.set(id, { owner: user.id, session: sessionHeaders()['X-CSRF-Token'], expires, csv })
  audit.record({
    actor: user.name,
    action: '导出操作审计',
    category: '账号',
    target: rows.length + ' 条',
    result: '成功',
  })
  return HttpResponse.json(
    { id, sha256, count: rows.length, expires_at: new Date(expires).toISOString() },
    { status: 201 },
  )
}
export const auditHandlers = [
  http.get(
    root,
    ({ request }) => authorize(request, admins) ?? paginate(request, useAuditPreview().events),
  ),
  http.post(root + '/exports', ({ request }) => once(request, () => prepare(request), admins)),
  http.get(root + '/exports/:id', ({ request, params }) => {
    const denied = authorize(request, admins)
    if (denied) return denied
    const report = reports.get(String(params.id))
    if (
      !report ||
      report.owner !== useAccountPreview().current?.id ||
      report.session !== sessionHeaders()['X-CSRF-Token']
    )
      return failure('无权读取该导出。', 404, 'NOT_FOUND')
    if (report.expires <= Date.now()) return failure('导出已过期。', 410, 'EXPIRED')
    return new HttpResponse(report.csv, {
      headers: { 'Content-Type': 'text/csv;charset=utf-8', 'Cache-Control': 'no-store' },
    })
  }),
]
