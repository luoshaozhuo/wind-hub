import { defineStore } from 'pinia'
import { ref } from 'vue'
import { WORKBENCH_MOCK } from '../api/workbench'

export const auditCategories = ['账号', '配置'] as const
export const auditResults = ['成功', '部分完成', '失败', '待核对'] as const
export type AuditCategory = (typeof auditCategories)[number]
export type AuditResult = (typeof auditResults)[number]
export type AuditEvent = {
  id: string
  at: string
  actor: string
  category: AuditCategory
  action: string
  target: string
  result: AuditResult
  source: '样例' | '本次预览'
}
type EventInput = Omit<AuditEvent, 'id' | 'at' | 'source'>
const key = 'wind-hub:preview-audit-v1'
const samples: AuditEvent[] = [
  {
    id: 'seed1',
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
function readEvents(): AuditEvent[] {
  if (!WORKBENCH_MOCK) return []
  try {
    const items = JSON.parse(sessionStorage.getItem(key) ?? 'null')
    if (Array.isArray(items)) return items
  } catch {
    /* Use synthetic examples if storage is unavailable. */
  }
  return [...samples]
}
export const useAuditPreview = defineStore('auditPreview', () => {
  const events = ref(readEvents())
  function record(input: EventInput) {
    if (!WORKBENCH_MOCK) return
    const { actor, category, action, target, result } = input
    events.value = [
      {
        id:
          globalThis.crypto?.randomUUID?.() ??
          Date.now() + '-' + Math.random().toString(36).slice(2),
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
    try {
      sessionStorage.setItem(key, JSON.stringify(events.value))
    } catch {
      /* In-memory fallback. */
    }
  }
  return { events, record }
})
