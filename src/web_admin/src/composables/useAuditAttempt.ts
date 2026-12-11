import { useAuditPreview } from '../stores/auditPreview'
import type { AuditResult, DataAuditKind, DataAuditScope } from '../stores/auditPreview'
import { useAccountPreview } from '../stores/accountPreview'

export function useAuditAttempt() {
  const audit = useAuditPreview()
  const account = useAccountPreview()
  return (
    action: string,
    target: string,
    kind: DataAuditKind = '操作',
    scope: DataAuditScope = '配置文件',
  ) => {
    const actor = account.current?.name ?? '演示会话'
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
