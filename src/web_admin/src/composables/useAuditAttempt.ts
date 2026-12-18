import { audit } from '../api/audit'
import type { AuditResult, DataAuditKind, DataAuditScope } from '../domain/admin'
import { useSession } from '../stores/session'

export function useAuditAttempt() {
  const account = useSession()
  return (
    action: string,
    target: string,
    kind: DataAuditKind = '操作',
    scope: DataAuditScope = '配置文件',
  ) => {
    const actor = account.current?.name ?? '当前会话'
    return (result: AuditResult) =>
      audit.record({
        actor,
        category: scope === '配置文件' ? '配置' : '数据治理',
        scope,
        kind,
        action,
        target,
        result,
      })
  }
}
