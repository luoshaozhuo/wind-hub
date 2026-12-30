import { it, expect } from 'vitest'
import { getResponse } from 'msw'
import { createPinia, setActivePinia } from 'pinia'
import { sessionHeaders } from '../src/mocks/authorization'
import { recordHandlers } from '../src/mocks/runRecords'

it('运行记录区分采集和落库，拒绝过时修订并隔离风场', async () => {
  setActivePinia(createPinia())
  const url = 'http://mock/api/run-records/tasks'
  const read = async (farm: string) =>
    (await getResponse(recordHandlers, new Request(url + '?farm_id=' + farm)))!.json()
  const before = await read('farm-a')
  const update = () =>
    getResponse(
      recordHandlers,
      new Request(url, {
        method: 'POST',
        headers: {
          ...sessionHeaders(),
          'Idempotency-Key': crypto.randomUUID(),
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          farm_id: 'farm-a',
          role: 'commander',
          store: true,
          enabled: false,
          keep_days: 60,
          expected_revision: before.revision,
        }),
      }),
    )
  expect((await update())?.status).toBe(200)
  expect((await update())?.status).toBe(409)
  expect((await read('farm-a')).tasks[1].settings).toMatchObject({
    store: true,
    enabled: false,
    keep_days: 60,
  })
  expect((await read('farm-b')).tasks[1].settings.store).toBe(false)
})
