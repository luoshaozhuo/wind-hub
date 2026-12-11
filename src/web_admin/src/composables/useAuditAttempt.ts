import { useAuditPreview } from '../stores/auditPreview'
import type { AuditResult } from '../stores/auditPreview'
import { useAccountPreview } from '../stores/accountPreview'

export function useAuditAttempt() {
  const audit = useAuditPreview()
  const account = useAccountPreview()
  return (action: string, target: string) => {
    const actor = account.current?.name ?? '演示会话'
    return (result: AuditResult) =>
      audit.record({ actor, category: '配置', action, target, result })
  }
}
