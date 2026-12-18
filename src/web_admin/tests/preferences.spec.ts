import { it, expect, vi } from 'vitest'
import { getResponse } from 'msw'
import { createPinia, setActivePinia } from 'pinia'
import { preferenceHandlers, preferences } from '../src/mocks/preferences'
import { sessionHeaders } from '../src/mocks/authorization'
import { useAccountPreview } from '../src/stores/accountPreview'

vi.mock('../src/native-config/store', () => ({
  workingDatabase: { value: { farms: [{ id: 'a' }, { id: 'b' }] } },
}))
it('本人偏好不能越权选择风场或夹带授权，失败保留原值', async () => {
  setActivePinia(createPinia())
  const user = useAccountPreview().current!
  user.role = '只读用户'
  user.farm_ids = ['a']
  const send = async (body: unknown, farm = true) =>
    (
      await getResponse(
        preferenceHandlers,
        new Request('http://mock/api/v1/sessions/current/' + (farm ? 'farm' : 'preferences'), {
          method: farm ? 'PUT' : 'PATCH',
          headers: {
            ...sessionHeaders(),
            'Idempotency-Key': crypto.randomUUID(),
            'Content-Type': 'application/json',
          },
          body: JSON.stringify(body),
        }),
      )
    )?.status
  expect(await send({ farm_id: 'a' })).toBe(200)
  expect(await send({ farm_id: 'b' })).toBe(403)
  expect(await send({ farm_id: 'missing' })).toBe(403)
  expect(await send({ role: '管理员', theme: 'dark' }, false)).toBe(400)
  expect(await send({ theme: 'dark', layout: 0, language: 'zh-CN' }, false)).toBe(200)
  expect(preferences(user.id)).toMatchObject({
    farm_id: 'a',
    theme: 'dark',
    layout: 0,
    language: 'zh-CN',
  })
  expect(preferences('other').farm_id).toBeUndefined()
  expect(await send({ farm_id: null })).toBe(200)
  expect(preferences(user.id).farm_id).toBeUndefined()
})
