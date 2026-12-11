// @vitest-environment node
import { afterAll, beforeAll, expect, it } from 'vitest'
import { setupServer } from 'msw/node'
import {
  addModule,
  projectOverview,
  readCompose,
  sampleCompose,
  saveCompose,
} from '../src/domain/composeDeployment'
import type { Lifecycle, Overview } from '../src/domain/overview'
import { overviewHandlers } from '../src/mocks/overview'

const server = setupServer(...overviewHandlers)
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }))
afterAll(() => server.close())
const url = 'http://wind-hub-mock.test/api/v1/ui-preview/overview'
const operate = (id: string, address: string, action: Lifecycle) =>
  fetch(url + '/instance-operation', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id, address, action }),
  })
async function runtime(id: string) {
  const base: Overview = await (await fetch(url)).json()
  return projectOverview(base, readCompose(), new Date().toISOString()).units.find(
    (unit) => unit.id === id,
  )?.runtime
}

it('allows all four actions for middleware, and preserves independent instances and assignments', async () => {
  saveCompose(addModule(sampleCompose(), 'host-10', 'nats'))
  const address = '192.168.10.21'
  expect(await runtime('nats')).toBe('running')
  expect((await operate('nats', address, 'delete')).status).toBe(409)
  expect((await operate('nats', address, 'stop')).ok).toBe(true)
  expect(await runtime('nats')).toBe('stopped')
  expect((await operate('nats', address, 'delete')).ok).toBe(true)
  expect(await runtime('nats')).toBeUndefined()
  expect(readCompose().nodes[1]?.services).not.toContain('nats')
  saveCompose(addModule(readCompose(), 'host-02', 'nats'))
  expect(await runtime('nats')).toBe('not-installed')
  expect((await operate('nats', address, 'start')).status).toBe(409)
  expect((await operate('nats', address, 'install')).ok).toBe(true)
  expect(await runtime('nats')).toBe('stopped')
  expect((await operate('nats', address, 'start')).ok).toBe(true)
  expect(await runtime('nats')).toBe('running')

  const added = 'nats-host-10@host-10'
  expect(await runtime(added)).toBe('not-installed')
  expect((await operate(added, address, 'install')).status).toBe(409)
  expect((await operate(added, '192.168.10.29', 'install')).ok).toBe(true)
  expect(await runtime(added)).toBe('stopped')
  expect(await runtime('nats')).toBe('running')
  expect(await (await fetch(url + '/instance-logs/' + encodeURIComponent(added))).json()).toEqual([
    expect.objectContaining({ message: '已安装，待启动' }),
  ])
  expect(readCompose().nodes[9]?.services).toContain('nats-host-10')
})

it('supports Configuration but blocks operations on hosts without management access', async () => {
  expect((await operate('configuration', '192.168.10.20', 'stop')).ok).toBe(true)
  expect(await runtime('configuration')).toBe('stopped')
  expect((await operate('configuration', '192.168.10.20', 'start')).ok).toBe(true)
  expect((await operate('redis-host-09@host-09', '192.168.10.28', 'install')).status).toBe(409)
  expect(await runtime('redis-host-09@host-09')).toBe('unknown')
  expect((await operate('sink', '192.168.10.23', 'stop')).status).toBe(409)
})

it('installs and starts Collector after adding it to another READY host, and deletes that assignment', async () => {
  const plan = sampleCompose()
  const index = plan.nodes.findIndex((node) => node.hostname === 'host-02')
  plan.nodes[index]!.services = plan.nodes[index]!.services.filter(
    (name) => name !== 'collector-realtime',
  )
  saveCompose(addModule(plan, 'host-01', 'collector-realtime'))
  const id = 'collector-realtime@host-01'
  const address = '192.168.10.20'
  expect(await runtime(id)).toBe('not-installed')
  expect((await operate(id, address, 'install')).ok).toBe(true)
  expect(await runtime(id)).toBe('stopped')
  expect((await operate(id, address, 'start')).ok).toBe(true)
  expect(await runtime(id)).toBe('running')
  expect((await operate(id, address, 'stop')).ok).toBe(true)
  expect((await operate(id, address, 'delete')).ok).toBe(true)
  expect(await runtime(id)).toBeUndefined()
})
