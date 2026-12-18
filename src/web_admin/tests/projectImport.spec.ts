import { it, expect, vi } from 'vitest'
import { getResponse } from 'msw'
import { createPinia, setActivePinia } from 'pinia'
import { sessionHeaders } from '../src/mocks/authorization'
import { projectImports } from '../src/mocks/projectImports'
import { useAccountPreview } from '../src/stores/accountPreview'
vi.mock('../src/native-config/store', () => ({
  decodeWorkingFile: async (bytes: Uint8Array) => ({
    hash: 'new',
    bytes,
    farms: [{ id: 'next' }],
    version: '2.1.0',
  }),
}))
vi.mock('../src/native-config/database', () => ({ validateForExport: vi.fn() }))
vi.mock('../src/mocks/registry', () => ({ setRegistry: vi.fn() }))
it('暂存不写工作库，重复上传检查字节摘要，替换重新校验主体与旧库基准', async () => {
  setActivePinia(createPinia())
  let hash = 'base'
  const replace = vi.fn(async () => {
    hash = 'new'
  })
  const handlers = projectImports(
    async () => ({ hash, farms: [{ id: 'old' }] }),
    replace,
    () => false,
  )
  const send = async (path: string, input: string | object, key: string = crypto.randomUUID()) =>
    (await getResponse(
      handlers,
      new Request('http://mock/api/v1/' + path, {
        method: 'POST',
        headers: {
          ...sessionHeaders(),
          'Content-Type':
            typeof input === 'string' ? 'application/vnd.sqlite3' : 'application/json',
          'Idempotency-Key': key,
        },
        body: typeof input === 'string' ? input : JSON.stringify(input),
      }),
    ))!
  const path = 'project/imports?base_digest=base'
  const bytes = 'SQLite format 3\0fixture'
  const stage = await (await send(path, bytes, 'upload')).json()
  expect(stage).toMatchObject({ added: ['next'], removed: ['old'], candidate_digest: 'new' })
  expect((await send(path, bytes + 'x', 'upload')).status).toBe(409)
  expect((await send(path, 'not-sqlite')).status).toBe(400)
  const payload = { base_digest: 'base', candidate_digest: 'new', import_id: stage.import_id }
  const check = await (await send('confirmations', { action: 'project.import', payload })).json()
  const body = { ...payload, confirmation_id: check.confirmation_id }
  expect((await send('project/import', { ...body, candidate_digest: 'other' })).status).toBe(409)
  hash = 'advanced'
  expect((await send('project/import', body)).status).toBe(409)
  hash = 'base'
  const user = useAccountPreview().current!
  user.role = '只读用户'
  expect((await send('project/import', body)).status).toBe(403)
  user.role = '管理员'
  expect(replace).not.toHaveBeenCalled()
  for (let i = 0; i < 2; i++)
    expect((await send('project/import', body, 'commit')).status).toBe(200)
  expect(replace).toHaveBeenCalledTimes(1)
  expect((await send('project/import', body)).status).toBe(409)
})
