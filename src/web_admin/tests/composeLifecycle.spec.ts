// @vitest-environment node
import { afterAll, beforeAll, expect, it, vi } from 'vitest'
import { setupServer } from 'msw/node'
import {
  projectOverview,
  readCompose,
  sampleCompose,
  saveCompose,
} from '../src/domain/composeDeployment'
import {
  currentEdgeState,
  getHostObservation,
  getHostReachability,
  type Lifecycle,
  type Overview,
} from '../src/domain/overview'
import { overviewHandlers } from '../src/mocks/overview'

const server = setupServer(...overviewHandlers)
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }))
afterAll(() => server.close())
const url = 'http://wind-hub-mock.test/api/v1/admin/runtime/overview'
const operate = (id: string, address: string, action: Lifecycle, farm = '') =>
  fetch(url + '/instance-operation', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id, address, action, farm }),
  })
const add = (hostname: string, address: string, role: string, farm = '') =>
  fetch(url + '/instance-add', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ hostname, address, role, farm }),
  })
async function runtime(id: string) {
  const base: Overview = await (await fetch(url)).json()
  return projectOverview(base, readCompose(), new Date().toISOString()).units.find(
    (unit) => unit.id === id,
  )?.runtime
}

it('adds and installs middleware independently, maintains distinct states and removes only the target', async () => {
  saveCompose(sampleCompose())
  const address = '192.168.10.21'
  const added = 'nats-host-10@host-10'
  expect(await runtime('nats')).toBe('running')
  expect((await add('host-10', '192.168.10.29', 'nats')).ok).toBe(true)
  expect(await runtime(added)).toBe('stopped')
  expect(await runtime('nats')).toBe('running')
  expect(await (await fetch(url + '/instance-logs/' + encodeURIComponent(added))).json()).toEqual([
    expect.objectContaining({ message: '已安装，待启动' }),
  ])
  expect((await operate(added, '192.168.10.29', 'start')).ok).toBe(true)
  expect(await runtime(added)).toBe('running')
  expect((await operate(added, '192.168.10.29', 'delete')).status).toBe(409)
  expect((await operate(added, '192.168.10.29', 'stop')).ok).toBe(true)
  expect((await operate(added, '192.168.10.29', 'delete')).ok).toBe(true)
  expect(await runtime(added)).toBeUndefined()
  expect(await runtime('nats')).toBe('running')
  expect((await operate('nats', address, 'install')).status).toBe(409)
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
  saveCompose(plan)
  const id = 'collector-realtime@host-01'
  const address = '192.168.10.20'
  expect(await runtime(id)).toBeUndefined()
  expect((await add('host-01', address, 'collector-realtime')).ok).toBe(true)
  expect(await runtime(id)).toBe('stopped')
  expect((await operate(id, address, 'start')).ok).toBe(true)
  expect(await runtime(id)).toBe('running')
  expect((await operate(id, address, 'stop')).ok).toBe(true)
  expect((await operate(id, address, 'delete')).ok).toBe(true)
  expect(await runtime(id)).toBeUndefined()
})

it('does not create a deployment assignment when a host is unready or a role conflicts', async () => {
  const original = sampleCompose()
  saveCompose(original)
  expect((await add('host-09', '192.168.10.28', 'nats')).status).toBe(409)
  expect((await add('host-10', '192.168.10.29', 'collector-realtime')).status).toBe(409)
  expect(readCompose().nodes).toEqual(original.nodes)
})

it('preserves independently observed Sink runtime and links when SSH management fails', async () => {
  saveCompose(sampleCompose())
  const base: Overview = await (await fetch(url)).json()
  const observed = projectOverview(base, readCompose(), new Date().toISOString())
  expect(getHostObservation(observed.hosts, 'host-04')).toBe('reachable')
  expect(getHostReachability(observed.hosts, 'host-04')).toBe('not-checked')
  expect(observed.units.find((unit) => unit.id === 'sink')?.runtime).toBe('running')
  const dataFlow = observed.edges.find((edge) => edge.from === 'nats' && edge.to === 'sink')
  expect(dataFlow).toBeDefined()
  expect(currentEdgeState(dataFlow!, observed)).toBe('reachable')
  expect((await operate('sink', '192.168.10.23', 'stop')).status).toBe(409)
})

it('tails newly started Kafka per instance, without adding live log entries after stop', async () => {
  saveCompose(sampleCompose())
  const id = 'kafka-host-02@host-02'
  const addr = '192.168.10.21'
  const logs = async () =>
    await (await fetch(url + '/instance-logs/' + encodeURIComponent(id))).json()
  const clock = vi.spyOn(Date, 'now').mockReturnValue(Date.now() + 2000)
  try {
    expect((await add('host-02', addr, 'kafka')).ok).toBe(true)
    expect((await operate(id, addr, 'start')).ok).toBe(true)
    const first = await logs()
    clock.mockReturnValue(Date.now() + 1000)
    const second = await logs()
    expect(second[0]?.id).not.toBe(first[0]?.id)
    expect(second[0]?.message).toContain('Mock')
    expect(await logs()).toEqual(second)
    expect((await operate(id, addr, 'stop')).ok).toBe(true)
    const stopped = await logs()
    clock.mockReturnValue(Date.now() + 1000)
    expect(await logs()).toEqual(stopped)
  } finally {
    clock.mockRestore()
  }
})

it('installs preassigned Data Generator through Add rather than showing a not-installed card', async () => {
  saveCompose(sampleCompose())
  expect(readCompose().nodes[6]?.services.filter((s) => s === 'data-generator')).toHaveLength(1)
  expect((await add('host-07', '192.168.10.26', 'data-generator')).ok).toBe(true)
  expect(await runtime('data-generator')).toBe('stopped')
  expect(readCompose().nodes[6]?.services.filter((s) => s === 'data-generator')).toHaveLength(1)
})

it('blocks remote control when only the container engine fails without discarding observed modules', async () => {
  saveCompose(sampleCompose())
  const base: Overview = await (await fetch(url)).json()
  const projected = projectOverview(base, readCompose(), new Date().toISOString())
  expect(getHostObservation(projected.hosts, 'host-05')).toBe('reachable')
  expect(getHostReachability(projected.hosts, 'host-05')).not.toBe('reachable')
  expect(projected.units.find(({ id }) => id === 'storage')?.runtime).toBe('running')
  expect((await operate('storage', '192.168.10.24', 'stop')).status).toBe(409)
  expect((await add('host-05', '192.168.10.24', 'nats')).status).toBe(409)
})

it('starts a new wind farm empty and isolates identical assignments, runtime and logs across farms', async () => {
  saveCompose(sampleCompose())
  const farms = ['farm-a', 'farm-b']
  const addr = '192.168.10.20'
  const read = async (farm: string) => {
    const result = await fetch(url + '?farm=' + farm)
    expect(result.ok).toBe(true)
    return projectOverview(await result.json(), readCompose(farm), new Date().toISOString(), false)
  }
  for (const farm of farms) {
    expect(await read(farm)).toMatchObject({ hosts: [], units: [], endpoints: [], edges: [] })
    const draft = readCompose(farm)
    saveCompose({ ...draft, nodes: [{ hostname: 'host-01', address: addr, services: [] }] }, farm)
    expect((await add('host-01', addr, 'configuration', farm)).ok).toBe(true)
    expect((await read(farm)).units[0]?.runtime).toBe('stopped')
  }
  const id = 'configuration@host-01'
  expect((await operate(id, addr, 'start', farms[0])).ok).toBe(true)
  expect((await read(farms[0]!)).units[0]?.runtime).toBe('running')
  expect((await read(farms[1]!)).units[0]?.runtime).toBe('stopped')
  const logs = async (farm: string) =>
    await (await fetch(url + '/instance-logs/' + encodeURIComponent(id) + '?farm=' + farm)).json()
  expect(await logs(farms[0]!)).toEqual(
    expect.arrayContaining([expect.objectContaining({ message: '已启动' })]),
  )
  expect(await logs(farms[1]!)).toEqual([expect.objectContaining({ message: '已安装，待启动' })])
  expect(readCompose().nodes).toHaveLength(10)
  expect(await runtime('configuration')).toBe('running')
})

it('samples host resources once per second even without SSH, but never invents data for an offline host', async () => {
  const plan = sampleCompose()
  saveCompose(plan)
  vi.useFakeTimers({ toFake: ['Date'] })
  try {
    const t = Date.now()
    const snapshot = async () => {
      const base: Overview = await (await fetch(url)).json()
      return projectOverview(base, plan, new Date().toISOString()).hosts
    }
    const first = await snapshot()
    vi.setSystemTime(t + 1000)
    const second = await snapshot()
    const sshUnavailable = second.find((host) => host.id === 'host-04')!
    expect(sshUnavailable.managementReachability).toBe('not-checked')
    expect(sshUnavailable.resources?.sampledAt).toBe(new Date(t + 1000).toISOString())
    expect(sshUnavailable.resources).not.toEqual(
      first.find((host) => host.id === 'host-04')?.resources,
    )
    expect(second.find((host) => host.id === 'host-09')?.resources).toBeUndefined()
    const empty: Overview = await (await fetch(url + '?farm=resource-test-empty')).json()
    expect(empty.hosts).toEqual([])
  } finally {
    vi.useRealTimers()
  }
})
