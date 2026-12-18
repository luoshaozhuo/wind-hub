// @vitest-environment node
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { setupServer } from 'msw/node'
import {
  type Log,
  type Overview,
  currentEdgeState,
  displayRuntime,
  endpointCountLabel,
  getHostReachability,
  reachCount,
  topologyNodes,
} from '../src/domain/overview'
import { setRegistry } from '../src/mocks/registry'
import { overviewHandlers } from '../src/mocks/overview'
import { workbenchHandlers } from '../src/mocks/workbench'

const server = setupServer(...overviewHandlers, ...workbenchHandlers)
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }))
afterAll(() => server.close())
function get(path = '') {
  return fetch('http://wind-hub-mock.test/api/v1/admin/runtime/overview' + path)
}
function operate(id: string, action: string) {
  return fetch('http://wind-hub-mock.test/api/v1/admin/runtime/overview/operation', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id, action }),
  })
}

describe('overview Mock API', () => {
  it('keeps all running modules on one host and preserves failure propagation', async () => {
    const snapshot: Overview = await (await get()).json()
    const host = snapshot.hosts[0]!
    const sink = snapshot.units.find(({ id }) => id === 'sink')!
    expect(host.managementReachability).toBe('reachable')
    expect(snapshot.hosts).toHaveLength(1)
    expect(new Set(snapshot.units.map((unit) => unit.hostId))).toEqual(new Set([host.id]))
    expect(snapshot.units.find(({ id }) => id === 'collector-reliable')?.hostname).toBe(
      'collector-reliable',
    )
    const disconnected = {
      ...snapshot,
      hosts: [{ ...host, managementReachability: 'unreachable' as const }],
    }
    const storage = snapshot.units.find(({ id }) => id === 'storage')!
    expect(storage.runtime).toBe('running')
    expect(
      displayRuntime(storage.runtime, getHostReachability(disconnected.hosts, storage.hostId)),
    ).toBe('unreachable')
    expect(displayRuntime(sink.runtime, getHostReachability(snapshot.hosts, sink.hostId))).toBe(
      'running',
    )
    expect(displayRuntime('running', 'not-checked')).toBe('unknown')
    expect(displayRuntime('not-installed', 'unreachable')).toBe('not-installed')
    expect(
      currentEdgeState(
        snapshot.edges.find(({ id }) => id === 'kafka-storage')!,
        disconnected,
      ),
    ).toBe('not-checked')
    expect(
      currentEdgeState(
        snapshot.edges.find(({ id }) => id === 'collector-nats')!,
        snapshot,
      ),
    ).toBe('reachable')
    expect(host.firewall.backend).toBe('iptables')
    expect(host.listening).toEqual(['22/tcp'])
    expect(host.published).toEqual([])
    expect(host.networks.map(({ name }) => name)).toContain('device_field')
    expect(sink.networks.map(({ name }) => name)).toEqual(['windhub'])
    expect(snapshot.endpoints[0]!.peers.map(({ state }) => state)).toEqual([
      'reachable',
      'reachable',
      'unreachable',
    ])
    expect(reachCount(snapshot.endpoints[0]!.peers)).toBe(2)
    expect(endpointCountLabel(snapshot.endpoints[0]!.peers)).toBe('2/3')
    expect(endpointCountLabel([{ label: 'pending', state: 'not-checked' }])).toBe('0/1')
    expect(snapshot.edges.find(({ id }) => id === 'sink-kafka')?.state).toBe('not-checked')
    expect(new Set(topologyNodes.map(({ id }) => id)).size).toBe(topologyNodes.length)
    expect(topologyNodes.map(({ id }) => String(id))).not.toContain('configuration')
    expect(snapshot.units.find(({ id }) => id === 'configuration')?.manageable).toBe(false)
  })

  it('refreshes metrics each tick on the single deployment host', async () => {
    const at = Date.now() + 2000
    const clock = vi.spyOn(Date, 'now').mockReturnValue(at)
    try {
      const first: Overview = await (await get()).json()
      clock.mockReturnValue(at + 1000)
      const second: Overview = await (await get()).json()
      expect(second.hosts[0]?.usage).not.toEqual(first.hosts[0]?.usage)
      expect(second.hosts[0]?.lastRetryAt).toBeUndefined()
      for (const id of [
        'collector',
        'collector-reliable',
        'sink',
        'redis',
        'nats',
        'gateway-g2',
        'storage',
      ]) {
        const old = first.units.find((unit) => unit.id === id)
        const current = second.units.find((unit) => unit.id === id)
        expect(current?.runtime).toBe(old?.runtime)
        expect(current?.telemetry?.sampledAt).not.toBe(old?.telemetry?.sampledAt)
        expect(current?.telemetry?.value).not.toBe(old?.telemetry?.value)
      }
      expect(second.units.find(({ id }) => id === 'data-generator')?.telemetry).toBeNull()
    } finally {
      clock.mockRestore()
    }
  })

  it('streams the latest ten Mock logs without repeating records or inventing logs for an undeployed module', async () => {
    const second = Math.ceil(Date.now() / 1000) * 1000 + 2000
    const clock = vi.spyOn(Date, 'now').mockReturnValue(second)
    try {
      const first: Log[] = await (await get('/logs/collector')).json()
      const sameTick: Log[] = await (await get('/logs/collector')).json()
      const offline: Log[] = await (await get('/logs/data-generator')).json()
      expect(first).toHaveLength(10)
      expect(first[0]?.message).toContain('Mock 采集速率')
      expect(sameTick).toEqual(first)
      clock.mockReturnValue(second + 1000)
      const next: Log[] = await (await get('/logs/collector')).json()
      expect(next).toHaveLength(10)
      expect(next[0]?.id).not.toBe(first[0]?.id)
      expect(next[1]?.id).toBe(first[0]?.id)
      expect(new Set(next.map(({ id }) => id)).size).toBe(10)
      expect(next[0]?.message).not.toBe(first[0]?.message)
      expect(await (await get('/logs/data-generator')).json()).toEqual(offline)
    } finally {
      clock.mockRestore()
    }
  })

  it('limits lifecycle actions by state and captures the newest ten logs independently', async () => {
    const logs: Log[] = await (await get('/logs/sink')).json()
    expect(logs).toHaveLength(10)
    expect(logs.map(({ time }) => time)).toEqual(
      logs
        .map(({ time }) => time)
        .sort()
        .reverse(),
    )
    expect((await operate('sink', 'start')).status).toBe(409)
    expect((await operate('sink', 'delete')).status).toBe(409)
    expect((await operate('redis', 'stop')).status).toBe(409)
    const afterStop: Overview = await (await operate('sink', 'stop')).json()
    expect(afterStop.units.find(({ id }) => id === 'sink')?.runtime).toBe('stopped')
    expect(afterStop.edges.find(({ id }) => id === 'nats-sink')?.state).toBe('not-checked')
    expect((await operate('sink', 'stop')).status).toBe(409)
    const admin = await fetch('http://wind-hub-mock.test/api/v1/admin/runtime/admin')
    const adminState = await admin.json()
    expect(adminState.modules.find((row: { id: string }) => row.id === 'sink')?.state).toBe(
      'stopped',
    )
    const reload = await fetch('http://wind-hub-mock.test/api/v1/admin/runtime/admin', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: 'sink', action: 'reload' }),
    })
    expect(reload.status).toBe(409)
    const updated: Log[] = await (await get('/logs/sink')).json()
    expect(updated).toHaveLength(10)
    expect(updated[0]?.message).toBe('已停止')
    const deleted: Overview = await (await operate('sink', 'delete')).json()
    const removed = deleted.units.find(({ id }) => id === 'sink')!
    expect(removed.runtime).toBe('not-installed')
    expect(removed.info).toEqual([])
    expect(removed.health).toBeNull()
    expect((await operate('sink', 'start')).status).toBe(409)
    expect((await operate('sink', 'delete')).status).toBe(409)
    expect((await operate('redis', 'delete')).status).toBe(409)
    const installed: Overview = await (await operate('sink', 'install')).json()
    const installingSink = installed.units.find(({ id }) => id === 'sink')
    expect(installingSink?.runtime).toBe('running')
    expect(installingSink?.health?.summary).toBe('待复检')
    expect(installingSink?.health?.sampledAt).toBeNull()
    expect(installingSink?.health?.checks).toHaveLength(2)
    expect(installingSink?.health?.checks.every(({ value }) => value === '待检测')).toBe(true)
    const later = Date.now() + 3000
    const clock = vi.spyOn(Date, 'now').mockReturnValue(later)
    try {
      const checked: Overview = await (await get()).json()
      const health = checked.units.find(({ id }) => id === 'sink')?.health
      expect(health?.summary).toBe('就绪')
      expect(health?.checks.map(({ label }) => label)).toEqual(['Kafka 投递任务', 'Redis 投递任务'])
    } finally {
      clock.mockRestore()
    }
    expect((await operate('data-generator', 'start')).status).toBe(409)
    const refused = await operate('data-generator', 'install')
    expect(refused.status).toBe(409)
    expect((await refused.json()).error.message).toContain('未列入')
    const { defaultDeployment, saveDeployment } = await import('../src/domain/deploymentPlan')
    const state = defaultDeployment()
    state.plan.roles.push('data-generator')
    const storage = new Map<string, string>()
    vi.stubGlobal('sessionStorage', {
      getItem: (key: string) => storage.get(key),
      setItem: (key: string, data: string) => storage.set(key, data),
    })
    try {
      expect(saveDeployment(state)).toBe(true)
      expect((await operate('data-generator', 'install')).ok).toBe(true)
    } finally {
      vi.unstubAllGlobals()
    }
  })
})

it('separates Ping and TCP, restricts installation to registered managed instances and rejects external Compose hosts', async () => {
  const farm = 'inventory-qa'
  const base = 'http://wind-hub-mock.test/api/v1/admin/runtime/'
  const post = (path: string, body: unknown) =>
    fetch(base + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  const local = { id: 'local', address: 'localhost', managed: true, farms: [farm] }
  const outside = { id: 'outside', address: '192.0.2.250', managed: false, farms: [farm] }
  setRegistry({
    servers: [local, outside],
    instances: [
      { id: 'cache', kind: 'redis', server: outside.id, port: 6379, managed: false, alias: '' },
      { id: 'bus', kind: 'nats', server: local.id, port: 4222, managed: true, alias: 'nats' },
      { id: 'shared', kind: 'redis', server: local.id, port: 6380, managed: false, alias: '' },
    ],
    dependencies: [],
  })
  try {
    const path = 'deployment?farm=' + farm
    const snapshot = await (await fetch(base + path)).json()
    expect(snapshot.servers[1]).toMatchObject({ ping: false, services: [{ tcp: true }] })
    expect(snapshot.compose.nodes.map((n: { hostname: string }) => n.hostname)).toEqual(['local'])
    const expected = snapshot.compose
    const plan = {
      ...expected,
      nodes: [...expected.nodes, { hostname: outside.id, address: outside.address, services: [] }],
    }
    expect((await post(path, { expected, plan })).status).toBe(409)
    const add = (host: typeof local, role: string, instance: string) =>
      post('overview/instance-add', {
        farm,
        hostname: host.id,
        address: host.address,
        role,
        instance,
      })
    expect((await add(outside, 'redis', 'cache')).status).toBe(409)
    expect((await add(local, 'redis', 'shared')).status).toBe(409)
    expect((await add(local, 'nats', 'bus')).status).toBe(200)
    const installed = await (await fetch(base + path)).json()
    expect(installed.compose.nodes[0].services).toEqual(['bus'])
  } finally {
    setRegistry(undefined)
  }
})
