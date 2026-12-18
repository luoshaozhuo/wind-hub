export const accountRoles = ['管理员', '运维人员', '只读用户'] as const
export type AccountRole = (typeof accountRoles)[number]
export type ProfileInput = { name: string; phone: string; email: string }
export type AdminUser = ProfileInput & {
  version?: number
  farm_ids?: string[]
  id: string
  role: AccountRole
  enabled: boolean
}
export const auditCategories = ['账号', '配置', '数据治理', '部署'] as const
export const auditResults = ['成功', '部分完成', '失败', '待核对'] as const
export type AuditCategory = (typeof auditCategories)[number]
export type AuditResult = (typeof auditResults)[number]
export const dataAuditScopes = ['数据治理', '配置文件'] as const
export type DataAuditScope = (typeof dataAuditScopes)[number]
export type DataAuditKind = '访问' | '下载' | '修改' | '操作'
export const dataAuditActors = ['手工', '外部应用'] as const
export type DataAuditActor = (typeof dataAuditActors)[number]

export type AuditEvent = {
  id: string
  at: string
  actor: string
  category: AuditCategory
  action: string
  target: string
  result: AuditResult
  source: string
  scope?: DataAuditScope
  kind?: DataAuditKind
  actorType?: DataAuditActor
}
export type EventInput = Omit<AuditEvent, 'id' | 'at' | 'source'>
