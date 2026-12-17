import { expect, it } from 'vitest'
import { serializeAuditCsv } from '../src/utils/auditExport'

it('exports approved fields only, marks source, and quotes possible formulas as text', () => {
  const record = {
    id: 'not-exported',
    at: '2026-12-10T00:00:00Z',
    actor: ' =1+1',
    category: '账号',
    action: '编辑用户',
    target: '样例,"账号"',
    result: '成功',
    source: '本次预览',
    password: 'must-not-export',
  } as const
  const csv = serializeAuditCsv([record])
  expect(csv).toContain('"时间（UTC）"')
  expect(csv).toContain('"\' =1+1"')
  expect(csv).toContain('"样例,""账号"""')
  expect(csv).toContain('"本次预览"')
  expect(csv).not.toContain('must-not-export')
  expect(csv).not.toContain('not-exported')
})
