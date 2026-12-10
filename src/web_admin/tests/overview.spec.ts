// @vitest-environment node
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { setupServer } from 'msw/node'
import {
  type Log,
  type Overview,
  currentEdgeState,
  displayRuntime,
  getHostReachability,
  reachCount,
  topologyNodes,
} from '../src/domain/overview'
import { overviewHandlers } from '../src/mocks/overview'

const server = setupServer(...overviewHandlers)
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }))
afterAll(() => server.close())
function get(path = '') {
  return fetch('http://wind-hub-mock.test/api/v1/ui-preview/overview' + path)
}
function operate(id: string, action: string) {
  return fetch('http://wind-hub-mock.test/api/v1/ui-preview/overview/operation', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id, action }),
  })
}

describe('overview Mock API', () => {
  it('keeps host detail separate from per-container networks and reflects mixed reachability', async () => {
    const snapshot: Overview = await (await get()).json()
    const host = snapshot.hosts[0]!
    const sink = snapshot.units.find(({ id }) => id === 'sink')!
    expect(host.managementReachability).toBe('reachable')
    const unreachable = snapshot.hosts.find(({ id }) => id === 'host-02')!
    expect(unreachable.managementReachability).toBe('unreachable')
    expect(new Date(unreachable.sampledAt).getTime()).toBeLessThan(
      new Date(host.sampledAt).getTime(),
    )
    const storage = snapshot.units.find(({ id }) => id === 'storage')!
    expect(storage.runtime).toBe('running')
    expect(
      displayRuntime(storage.runtime, getHostReachability(snapshot.hosts, storage.hostId)),
    ).toBe('unreachable')
    expect(displayRuntime(sink.runtime, getHostReachability(snapshot.hosts, sink.hostId))).toBe(
      'running',
    )
    expect(displayRuntime('running', 'not-checked')).toBe('unknown')
    expect(displayRuntime('not-installed', 'unreachable')).toBe('not-installed')
    expect(
      currentEdgeState(
        snapshot.edges.find(({ id }) => id === 'kafka-storage')!,
        snapshot,
      ),
    ).toBe('not-checked')
    expect(
      currentEdgeState(
        snapshot.edges.find(({ id }) => id === 'collector-nats')!,
        snapshot,
      ),
    ).toBe('reachable')
    const unavailable = await operate('storage', 'stop')
    expect(unavailable.status).toBe(409)
    expect((await unavailable.json()).error.message).toContain('宿主机')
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
    expect(snapshot.edges.find(({ id }) => id === 'sink-kafka')?.state).toBe('not-checked')
    expect(new Set(topologyNodes.map(({ id }) => id)).size).toBe(topologyNodes.length)
    expect(topologyNodes.map(({ id }) => String(id))).not.toContain('configuration')
    expect(snapshot.units.find(({ id }) => id === 'configuration')?.manageable).toBe(false)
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
    expect(installed.units.find(({ id }) => id === 'sink')?.runtime).toBe('running')
    expect((await operate('data-generator', 'start')).status).toBe(409)
    expect((await operate('data-generator', 'install')).ok).toBe(true)
  })
})
