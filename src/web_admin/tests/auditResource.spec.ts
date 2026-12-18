import { it, expect, vi } from 'vitest'
import { getResponse } from 'msw'
import { createPinia, setActivePinia } from 'pinia'
import { sessionHeaders } from '../src/mocks/authorization'
import { auditHandlers } from '../src/mocks/audit'
import { useAccountPreview } from '../src/stores/accountPreview'

it('审计导出按当前授权和已选记录生成，禁止重放扩展范围、跨会话下载和超期读取', async () => {
  setActivePinia(createPinia())
  const root = 'http://mock/api/v1/audit'
  const read = (url: string) => getResponse(auditHandlers, new Request(url))
  const page = await (await read(root + '?page_size=1'))!.json()
  expect(page.items).toHaveLength(1)
  expect(page.next_cursor).toBeTruthy()
  const key = crypto.randomUUID()
  const send = (ids: string[]) =>
    getResponse(
      auditHandlers,
      new Request(root + '/exports', {
        method: 'POST',
        headers: {
          ...sessionHeaders(),
          'Idempotency-Key': key,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ ids, format: 'csv' }),
      }),
    )
  const ids = [page.items[0].id]
  const report = await (await send(ids))!.json()
  expect(report.count).toBe(1)
  expect((await (await send(ids))!.json()).id).toBe(report.id)
  expect((await send([...ids, 'fake']))?.status).toBe(409)
  const url = root + '/exports/' + report.id
  expect((await (await read(url))!.text()).split('\r\n')).toHaveLength(2)
  const clock = vi.spyOn(Date, 'now').mockReturnValue(Date.parse(report.expires_at) + 1)
  try {
    expect((await read(url))?.status).toBe(410)
  } finally {
    clock.mockRestore()
  }
  sessionHeaders(true)
  expect((await read(url))?.status).toBe(404)
  useAccountPreview().current!.role = '只读用户'
  expect((await read(root))?.status).toBe(403)
})
