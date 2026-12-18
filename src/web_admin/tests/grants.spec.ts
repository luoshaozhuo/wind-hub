import { it, expect, vi } from 'vitest'
import { getResponse } from 'msw'
import { createPinia, setActivePinia } from 'pinia'
import { grantHandlers } from '../src/mocks/grants'
import { sessionHeaders } from '../src/mocks/authorization'
import { useAccountPreview } from '../src/stores/accountPreview'

vi.mock('../src/native-config/store', () => ({
  workingDatabase: { value: { hash: 'working', farms: [{ id: 'wh' }] } },
}))
it('授权校验主体、风场、版本与核对单，拒绝自行提权和过期重放', async () => {
  setActivePinia(createPinia())
  const store = useAccountPreview()
  const user = store.users[1]!
  const send = (path: string, body: unknown, method = 'POST') =>
    getResponse(
      grantHandlers,
      new Request('http://mock/api/v1/' + path, {
        method,
        headers: {
          ...sessionHeaders(),
          'Idempotency-Key': crypto.randomUUID(),
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      }),
    )
  const payload = { role_ids: ['viewer'], farm_ids: ['wh'], version: 1 }
  const preview = { id: user.id, action: 'users.roles', payload }
  const path = 'users/' + user.id + '/roles'
  expect((await send('confirmations', { ...preview, id: store.current!.id }))?.status).toBe(403)
  expect(
    (await send('confirmations', { ...preview, payload: { ...payload, farm_ids: ['x'] } }))?.status,
  ).toBe(400)
  const { confirmation_id } = await (await send('confirmations', preview))!.json()
  expect(
    (await send(path, { ...payload, role_ids: ['admin'], confirmation_id }, 'PUT'))?.status,
  ).toBe(409)
  expect((await send(path, { ...payload, confirmation_id }, 'PUT'))?.status).toBe(200)
  expect(user).toMatchObject({ role: '只读用户', farm_ids: ['wh'], version: 2 })
  expect((await send(path, { ...payload, confirmation_id }, 'PUT'))?.status).toBe(409)
})
