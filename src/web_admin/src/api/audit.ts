import type { EventInput, AuditResult, AuditEvent } from '../domain/admin'
import { resource } from './resource'
import { API_BASE } from './client'
import { queryClient } from './queryClient'

function refresh() {
  void queryClient.invalidateQueries({ queryKey: ['admin', 'audit'] })
}
// 正式审计由服务端依据实际操作生成，不接受浏览器上报的操作者与结果。
export const audit = {
  async record(input: EventInput) {
    let id: string | undefined
    if (import.meta.env.VITE_API_MODE === 'mock') {
      const { useAuditPreview } = await import('../stores/auditPreview')
      const { useAccountPreview } = await import('../stores/accountPreview')
      const actor = useAccountPreview().current?.name
      if (actor) id = useAuditPreview().record({ ...input, actor })
    }
    refresh()
    return id
  },
  async settle(pending: Promise<string | undefined>, result: AuditResult) {
    const id = await pending
    if (id && import.meta.env.VITE_API_MODE === 'mock') {
      const { useAuditPreview } = await import('../stores/auditPreview')
      useAuditPreview().settle(id, result)
    }
    refresh()
  },
}
type AuditReport = { id: string; count: number; expires_at: string; sha256: string }
export async function exportAudit(rows: AuditEvent[], signal: AbortSignal) {
  const report = await resource<AuditReport>(
    'audit/exports',
    { format: 'csv', ids: rows.map((e) => e.id) },
    signal,
  )
  if (!report.id || report.count !== rows.length || !(Date.parse(report.expires_at) > Date.now()))
    throw Error('审计导出范围不匹配或已过期。')
  const response = await fetch(
    API_BASE + '/api/v1/audit/exports/' + encodeURIComponent(report.id),
    {
      credentials: 'include',
      cache: 'no-store',
      redirect: 'error',
      signal: AbortSignal.any([signal, AbortSignal.timeout(30000)]),
    },
  )
  if (!response.ok || !response.headers.get('Content-Type')?.startsWith('text/csv'))
    throw Error('请核对审计导出权限及有效期。')
  const blob = await response.blob()
  const digest = await crypto.subtle.digest('SHA-256', await blob.arrayBuffer())
  if (
    Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('') !==
    report.sha256
  )
    throw Error('审计文件校验失败。')
  signal.throwIfAborted()
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = 'wind-hub-audit-' + new Date().toISOString().slice(0, 10) + '.csv'
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  refresh()
}
