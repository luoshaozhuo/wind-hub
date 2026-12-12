import { defineStore } from 'pinia'
import { ref } from 'vue'
import { WORKBENCH_MOCK } from '../api/workbench'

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
  source: '样例' | '本次预览'
  scope?: DataAuditScope
  kind?: DataAuditKind
  actorType?: DataAuditActor
}
type EventInput = Omit<AuditEvent, 'id' | 'at' | 'source'>
const key = 'wind-hub:preview-audit-v1'
const samples: AuditEvent[] = [
  {
    id: 'sample-governance-access',
    at: '2026-12-10T08:16:00Z',
    actor: '样例分析应用',
    actorType: '外部应用',
    category: '数据治理',
    scope: '数据治理',
    kind: '访问',
    action: '查询历史测点',
    target: 'wtg-001 / 有功功率',
    result: '成功',
    source: '样例',
  },
  {
    id: 'sample-data-download',
    at: '2026-12-10T08:15:50Z',
    actor: '样例管理员',
    actorType: '手工',
    category: '数据治理',
    scope: '数据治理',
    kind: '下载',
    action: '导出历史样本 CSV',
    target: 'wtg-002 / 电量',
    result: '成功',
    source: '样例',
  },
  {
    id: 'sample-config-apply',
    at: '2026-12-10T08:15:30Z',
    actor: '样例管理员',
    category: '配置',
    scope: '配置文件',
    kind: '修改',
    action: '修改测点配置',
    target: '示例风场 / 有功功率',
    result: '成功',
    source: '样例',
  },
  {
    id: 'seed1',
    scope: '配置文件',
    kind: '操作',
    at: '2026-12-10T08:15:00Z',
    actor: '样例管理员',
    category: '配置',
    action: '通知模块更新',
    target: '示例风场',
    result: '部分完成',
    source: '样例',
  },
  {
    id: 'seed2',
    at: '2026-12-10T08:10:00Z',
    actor: '样例管理员',
    category: '账号',
    action: '编辑用户',
    target: 'mock-viewer',
    result: '成功',
    source: '样例',
  },
]
function upgrade(event: AuditEvent): AuditEvent {
  if (event.scope && event.kind === '访问' && /^(下载|导出)/.test(event.action))
    return { ...event, kind: '下载' }
  if (event.category !== '配置' || event.scope) return event
  const kind = {
    下载配置备份: '下载',
    恢复配置库: '修改',
    应用数据通路: '修改',
    通知模块更新: '操作',
  }[event.action] as DataAuditKind | undefined
  return kind ? { ...event, scope: '配置文件', kind } : event
}
function readEvents(): AuditEvent[] {
  if (!WORKBENCH_MOCK) return []
  try {
    const items = JSON.parse(sessionStorage.getItem(key) ?? 'null')
    if (Array.isArray(items)) {
      return [
        ...items.filter((item) => item?.source === '本次预览').map(upgrade),
        ...samples,
      ].slice(0, 250)
    }
  } catch {
    /* Use synthetic examples if storage is unavailable. */
  }
  return [...samples]
}
export const useAuditPreview = defineStore('auditPreview', () => {
  const events = ref(readEvents())
  function persist() {
    try {
      sessionStorage.setItem(key, JSON.stringify(events.value))
    } catch {
      /* In-memory fallback. */
    }
  }
  function record(input: EventInput) {
    if (!WORKBENCH_MOCK) return
    const { actor, category, action, target, result, scope, kind, actorType } = input
    const id =
      globalThis.crypto?.randomUUID?.() ?? Date.now() + '-' + Math.random().toString(36).slice(2)
    events.value = [
      {
        id,
        scope,
        kind,
        actorType: actorType ?? (scope && kind && kind !== '操作' ? '手工' : undefined),
        at: new Date().toISOString(),
        actor,
        category,
        action,
        target,
        result,
        source: '本次预览' as const,
      },
      ...events.value,
    ].slice(0, 250)
    persist()
    return id
  }
  function settle(id: string, result: AuditResult) {
    const row = events.value.find((item) => item.id === id && item.source === '本次预览')
    if (!row) return
    row.result = result
    persist()
  }
  return { events, record, settle }
})
