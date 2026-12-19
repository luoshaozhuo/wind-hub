// @vitest-environment node
import { afterAll, beforeAll, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { setupServer } from 'msw/node'
import { overviewHandlers } from '../src/mocks/overview'

setActivePinia(createPinia())
const server = setupServer(...overviewHandlers)
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }))
afterAll(() => server.close())
const endpoint = 'http://wind-hub-mock.test/api/v1/logs'
async function find(filters: Record<string, string> = {}) {
  const result = await fetch(endpoint + '?' + new URLSearchParams({ farm_id: '', ...filters }))
  expect(result.ok).toBe(true)
  return (await result.json()).items as {
    host: string
    module: string
    level: string
    time: string
  }[]
}

it('filters archived Mock logs by host, module, window, level and keyword without generating live rows', async () => {
  const filters = { host: 'host-01', unit: 'configuration', level: 'ERROR', keyword: '超时' }
  const rows = await find(filters)
  expect(rows).toHaveLength(1)
  expect(rows[0]).toMatchObject({ host: 'host-01', module: 'configuration', level: 'ERROR' })
  expect(await find({ ...filters, start: rows[0]!.time, end: rows[0]!.time })).toEqual([])
  expect(
    await find({
      ...filters,
      start: rows[0]!.time,
      end: new Date(Date.parse(rows[0]!.time) + 1).toISOString(),
    }),
  ).toEqual(rows)
  expect(await find({ ...filters, start: new Date().toISOString() })).toEqual([])
  expect(await find({ ...filters, host: 'host-02' })).toEqual([])
  expect(await find({ ...filters, keyword: '不存在' })).toEqual([])
  expect(await find(filters)).toEqual(rows)
})

it('does not leak demo logs into a newly created farm', async () => {
  expect((await find()).length).toBeGreaterThan(0)
  expect(await find({ farm_id: 'new-archive-farm' })).toEqual([])
})
