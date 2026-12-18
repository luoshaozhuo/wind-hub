import { expect, it, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { sessionHeaders } from '../src/mocks/authorization'
import { getResponse } from 'msw'
import { taskHandlers, clearTasks } from '../src/mocks/taskRuntime'
import type { DeploymentSnapshot } from '../src/api/deployment'

vi.mock('../src/mocks/adminResources', () => ({ currentFile: async () => ({ hash: 'working' }) }))
vi.mock('../src/native-config/database', () => ({
  taskBindings: async () => [
    {
      id: 'live',
      service_id: 'collector-realtime',
      hostname: 'collector-realtime',
      enabled: 1,
      effective_enabled: 1,
      farm_enabled: 1,
      service_enabled: 1,
    },
    {
      id: 'history',
      service_id: 'collector-reliable',
      hostname: 'collector-reliable',
      enabled: 1,
      effective_enabled: 1,
      farm_enabled: 1,
      service_enabled: 1,
    },
  ],
}))

it('checks readiness again on both commands and isolates collector roles', async () => {
  setActivePinia(createPinia())
  const unit = {
    id: 'collector-realtime@server',
    hostId: 'server',
    hostname: 'collector-realtime',
    runtime: 'running',
    health: { summary: 'STARTING', checks: [] },
  }
  const handlers = taskHandlers(
    () =>
      ({
        units: [unit],
        checks: { server: { status: 'ready' } },
        compose: { doc: { services: { 'collector-realtime': {} } } },
      }) as unknown as DeploymentSnapshot,
  )
  const base = 'http://mock/api/v1/'
  const path = 'admin/runtime/tasks?farm=test&table=task_collector&hash=working'
  const post = (url: string, body: unknown, key: string = crypto.randomUUID()) =>
    getResponse(
      handlers,
      new Request(base + url, {
        method: 'POST',
        headers: {
          ...sessionHeaders(),
          'Idempotency-Key': key,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      }),
    )
  const preview = async (id: string, action: string) =>
    post('confirmations', {
      action: 'admin.runtime.tasks',
      farm_id: 'test',
      base_digest: 'working',
      payload: { table: 'task_collector', id, action },
    })
  const read = (url: string) => getResponse(handlers, new Request(base + url))
  expect((await preview('live', 'start'))?.status).toBe(412)
  unit.health.summary = 'READY'
  expect((await preview('history', 'start'))?.status).toBe(412)
  const input = { id: 'live', action: 'start' }
  expect((await post(path.replace('working', 'old'), input))?.status).toBe(409)
  expect((await post(path, input))?.status).toBe(409)
  const check = await (await preview('live', 'start'))!.json()
  const payload = { ...input, confirmation_id: check.confirmation_id }
  const accepted = await post(path, payload, 'start1')
  expect(accepted?.status).toBe(202)
  expect(accepted?.headers.get('Location')).toBe('/api/v1/operations/start1')
  expect((await post(path, payload, 'start1'))?.status).toBe(202)
  expect((await post(path, { ...payload, action: 'stop' }, 'start1'))?.status).toBe(409)
  expect(await (await read('operations/start1'))!.json()).toMatchObject({ state: 'SUCCEEDED' })
  expect(await (await read(path))!.json()).toMatchObject({
    items: [
      { running: true, ready: true },
      { running: null, ready: false },
    ],
  })
  const stop = await (await preview('live', 'stop'))!.json()
  const command = { id: 'live', action: 'stop', confirmation_id: stop.confirmation_id }
  unit.health.summary = 'DEGRADED'
  expect((await post(path, command))?.status).toBe(412)
  unit.health.summary = 'READY'
  expect((await post(path, command))?.status).toBe(202)
  clearTasks('test', unit.id)
})
