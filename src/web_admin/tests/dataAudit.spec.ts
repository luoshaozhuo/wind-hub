import { expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { filterDataAudit } from '../src/domain/dataAudit'
import { resolveLocation, taskPages } from '../src/domain/workspaces'
import { useAuditPreview } from '../src/stores/auditPreview'

vi.mock('../src/api/workbench', () => ({ WORKBENCH_MOCK: true }))

it('adds the audit tab only to Admin governance and preserves old audit links', () => {
  expect(taskPages.at(-1)).toEqual(['DataAudit', '数据审计'])
  expect(resolveLocation('#/admin/DataAudit').page).toBe('DataAudit')
  expect(resolveLocation('#/analysis/DataAudit').page).toBe('Explore')
  expect(resolveLocation('#/admin/Audit').page).toBe('Audit')
})

it('separates access and changes, excludes account data and traces confirmed results by ID', () => {
  setActivePinia(createPinia())
  const audit = useAuditPreview()
  const id = audit.record({
    actor: '测试账户',
    category: '配置',
    scope: '配置文件',
    kind: '修改',
    action: '应用数据通路',
    target: '测试风场',
    result: '待核对',
  })!
  audit.record({
    actor: '测试账户',
    category: '账号',
    action: '编辑用户',
    target: '测试风场',
    result: '成功',
  })
  const find = (view: 'all' | '访问' | '修改', query: string, result = 'all') =>
    filterDataAudit(audit.events, { view, query, scope: 'all', result })
  expect(find('访问', '测试风场')).toHaveLength(0)
  expect(find('修改', '测试风场')).toHaveLength(1)
  expect(find('all', '测试风场').map((row) => row.id)).toEqual([id])
  expect(find('all', id, '待核对')).toHaveLength(1)
  audit.settle(id, '成功')
  expect(find('all', id, '成功')).toHaveLength(1)
  expect(
    filterDataAudit(audit.events, {
      view: 'all',
      scope: '数据治理',
      result: 'all',
      query: id,
    }),
  ).toHaveLength(0)
})

it('filters real access, download and change records by actor, never tab visits or operational events', () => {
  setActivePinia(createPinia())
  const audit = useAuditPreview()
  const base = {
    actor: 'QA',
    category: '数据治理',
    scope: '数据治理',
    target: 'test-dataset',
    result: '成功',
  } as const
  audit.record({ ...base, kind: '访问', action: '打开治理视图' })
  audit.record({ ...base, kind: '操作', action: '刷新运行状态' })
  const download = audit.record({ ...base, kind: '下载', action: '导出数据' })
  const access = audit.record({ ...base, kind: '访问', action: '查询测点', actorType: '外部应用' })
  expect(
    filterDataAudit(audit.events, {
      view: 'all',
      scope: 'all',
      result: 'all',
      query: 'test-dataset',
    }).map(({ id }) => id),
  ).toEqual([access, download])
  expect(
    filterDataAudit(audit.events, {
      view: '下载',
      actorType: '手工',
      scope: 'all',
      result: 'all',
      query: 'test-dataset',
    }).map(({ id }) => id),
  ).toEqual([download])
  expect(
    filterDataAudit(audit.events, {
      view: 'all',
      actorType: '外部应用',
      scope: 'all',
      result: 'all',
      query: 'test-dataset',
    }).map(({ id }) => id),
  ).toEqual([access])
})
