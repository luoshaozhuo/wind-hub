import { expect, it, vi } from 'vitest'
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
      effective_enabled: 1,
      farm_enabled: 1,
      service_enabled: 1,
    },
    {
      id: 'history',
      service_id: 'collector-reliable',
      hostname: 'collector-reliable',
      effective_enabled: 1,
      farm_enabled: 1,
      service_enabled: 1,
    },
  ],
}))

it('checks readiness again on both commands and isolates collector roles', async () => {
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
  const send = async (id: string, action: string, hash = 'working') =>
    getResponse(
      handlers,
      new Request(
        'http://mock/api/v1/admin/runtime/tasks?farm=test&table=task_collector&hash=' + hash,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id, action }),
        },
      ),
    )
  expect((await send('live', 'start'))?.status).toBe(409)
  unit.health.summary = 'READY'
  expect((await send('history', 'start'))?.status).toBe(409)
  expect((await send('live', 'start', 'old'))?.status).toBe(409)
  expect(await (await send('live', 'start'))?.json()).toMatchObject([
    { running: true, ready: true },
    { running: false, ready: false },
  ])
  unit.health.summary = 'DEGRADED'
  expect((await send('live', 'stop'))?.status).toBe(409)
  unit.health.summary = 'READY'
  expect((await send('live', 'stop'))?.status).toBe(200)
  clearTasks('test', unit.id)
})
