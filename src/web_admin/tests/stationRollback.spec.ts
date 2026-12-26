import { expect, it, vi } from 'vitest'
import { stageDatabase, checkImport } from '../src/api/project'
import { resource } from '../src/api/resource'
vi.mock('../src/api/resource', () => ({ resource: vi.fn() }))
const request = vi.mocked(resource)
const source = { farm_id: 'farm', publication_id: 'last', rollback_digest: 'before' }
const stage = {
  base_digest: 'work',
  import_id: 'one',
  candidate_digest: 'before',
  expires_at: new Date(Date.now() + 120000).toISOString(),
}
it('退回指定发布前备份，必须复核工作库和备份摘要', async () => {
  request.mockResolvedValueOnce(stage)
  const result = await stageDatabase('work', source)
  expect(request).toHaveBeenLastCalledWith('project/imports', {
    source: 'rollback',
    farm_id: 'farm',
    publication_id: 'last',
    base_digest: 'work',
  })
  request.mockResolvedValueOnce({ ...stage, confirmation_id: 'check' })
  expect(await checkImport(result)).toMatchObject({
    confirmation_id: 'check',
    candidate_digest: 'before',
    base_digest: 'work',
  })
})
it('拒绝返回另一份备份或过期候选', async () => {
  request.mockResolvedValueOnce({ ...stage, candidate_digest: 'another' })
  await expect(stageDatabase('work', source)).rejects.toThrow('摘要')
  request.mockResolvedValueOnce({ ...stage, expires_at: new Date(0).toISOString() })
  await expect(stageDatabase('work', source)).rejects.toThrow('过期')
})
