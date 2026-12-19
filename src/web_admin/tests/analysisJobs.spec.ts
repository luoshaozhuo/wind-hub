// @vitest-environment node
import { it, expect } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { getResponse } from 'msw'
import { sessionHeaders } from '../src/mocks/authorization'
import { analysisHandlers } from '../src/mocks/analysisJobs'
it('limits jobs to a session, farm, plan version and dataset and rejects repeated cancellation', async () => {
  setActivePinia(createPinia())
  const handlers = analysisHandlers(async () => true)
  const call = async (path: string, body?: unknown) =>
    (await getResponse(
      handlers,
      new Request('http://mock/api/v1/analysis/' + path, {
        method: body ? 'POST' : 'GET',
        headers: {
          ...sessionHeaders(),
          'Content-Type': 'application/json',
          'Idempotency-Key': crypto.randomUUID(),
        },
        body: JSON.stringify(body),
      }),
    ))!
  const farm_id = 'wind'
  const plan = await (
    await call('plans', { farm_id, name: '时域', method: 'time', params: { parameter: 0 } })
  ).json()
  const input = {
    farm_id,
    plan_id: plan.plan_id,
    version: plan.version,
    selection: { device: 'WTG-01', signal: 'power', start: 0, length: 120 },
    dataset_version: 'wind-hub-synthetic-v1',
  }
  expect((await call('jobs', { ...input, version: 2 })).status).toBe(409)
  expect((await call('jobs', { ...input, dataset_version: 'changed' })).status).toBe(409)
  const job = await (await call('jobs', input)).json()
  const path = 'jobs/' + job.job_id
  expect((await call(path + '?farm_id=other')).status).toBe(404)
  expect((await call(path + '/cancel', { farm_id })).status).toBe(200)
  expect((await call(path + '/cancel', { farm_id })).status).toBe(409)
  expect((await (await call(path + '?farm_id=wind')).json()).state).toBe('cancelled')
  sessionHeaders(true)
  expect((await call(path + '?farm_id=wind')).status).toBe(404)
})
