import { expect, it } from 'vitest'
import {
  addModule,
  baselineStatus,
  canAdd,
  checkMockHost,
  exportCompose,
  hostStatus,
  nextMockHost,
  parseCompose,
  projectOverview,
  sampleCompose,
} from '../src/domain/composeDeployment'

it('assigns roles across ten hosts and limits only wind-hub roles across hosts', () => {
  const plan = sampleCompose()
  expect(plan.nodes).toHaveLength(10)
  expect(canAdd(plan, 'host-10', 'collector-reliable')).toBe(false)
  expect(canAdd(plan, 'host-10', 'redis')).toBe(true)
  const added = addModule(plan, 'host-10', 'redis')
  expect(added.nodes[9]?.services).toEqual(['redis-host-10'])
  expect(parseCompose(exportCompose(added)).nodes).toEqual(added.nodes)
  expect(() => addModule(plan, 'host-10', 'gateway-g1')).toThrow('不可重复')
})

it('reads Compose anchors, matches image, preserves unrelated values and never invents host placement', () => {
  const src =
    'x-image: &image wind-hub:0.2.0-rc.1\nservices:\n  sink:\n    image: *image\n  storage:\n    image: *image\nvolumes:\n  data: {}\n'
  const parsed = parseCompose(src, sampleCompose().nodes)
  expect(parsed.baseline).toBe('wind-hub:0.2.0-rc.1')
  expect(baselineStatus(parsed)).toBe('通过')
  expect(baselineStatus({ ...parsed, baseline: 'wind-hub:0.1.0' })).toBe('未通过')
  expect(parsed.nodes.every((host) => host.services.length === 0)).toBe(true)
  expect(parseCompose(exportCompose(parsed)).doc.volumes).toEqual({ data: {} })
  expect(parseCompose(src.replace('wind-hub:0.2.0-rc.1', 'wind-hub:unknown')).baseline).toBe('')
})

it('rejects duplicate input, repeated scale and cyclic YAML without taking any action', () => {
  expect(() => parseCompose('services:\n  sink: { image: foo }\n  sink: { image: bar }')).toThrow(
    '无法解析',
  )
  expect(() => parseCompose('services:\n  sink: { image: foo, deploy: { replicas: 2 } }')).toThrow(
    '只允许一个',
  )
  expect(() => parseCompose('services: &s { sink: *s }')).toThrow('循环引用')
  expect(() =>
    parseCompose(
      'services:\n  sink: { image: foo }\n  sink-2: { image: foo, x-wind-hub-role: sink }',
    ),
  ).toThrow('只允许一个')
})

it('keeps recorded management status distinct from module runtime', () => {
  const plan = sampleCompose()
  expect(hostStatus(plan.nodes[3]!)).toBe('ssh')
  expect(hostStatus(plan.nodes[8]!)).toBe('offline')
  const projected = projectOverview(
    { hosts: [], units: [], edges: [], endpoints: [] },
    plan,
    '2026-12-11T10:20:00Z',
  )
  expect(projected.hosts[3]?.managementReachability).toBe('not-checked')
  expect(projected.hosts[8]?.managementReachability).toBe('unreachable')
  expect(
    projected.units.filter((u) => u.hostId === 'host-09').every((u) => u.runtime === 'unknown'),
  ).toBe(true)
})

it('suggests real, collision-free field values for a new Mock host', () => {
  const { nodes } = sampleCompose()
  const first = nextMockHost(nodes)
  expect(first).toEqual({ hostname: 'host-11', address: '192.0.2.11' })
  expect(nextMockHost([...nodes, { ...first, services: [] }])).toEqual({
    hostname: 'host-12',
    address: '192.0.2.12',
  })
})

it('checks engine presence and usability only when SSH is available', () => {
  const check = (address: string) => checkMockHost({ hostname: 'host', address })
  expect(check('192.168.10.20')).toEqual({ ping: true, ssh: true, engine: 'ready' })
  expect(check('192.168.10.23')).toEqual({ ping: true, ssh: false, engine: 'unchecked' })
  expect(check('192.168.10.24')).toEqual({ ping: true, ssh: true, engine: 'unavailable' })
  expect(check('192.0.2.249')).toEqual({ ping: true, ssh: true, engine: 'missing' })
  expect(check('192.0.2.250')).toEqual({ ping: false, ssh: false, engine: 'unchecked' })
})

it('plans two managed Redis instances independently without starting them', () => {
  const empty = {
    nodes: [{ hostname: 'site', address: 'localhost', services: [] }],
    baseline: '',
    doc: { services: {} },
  }
  const first = addModule(empty, 'site', 'redis', 'redis-1')
  const both = addModule(first, 'site', 'redis', 'redis-2')
  expect(both.nodes[0]?.services).toEqual(['redis-1', 'redis-2'])
  expect(both.doc.services).toMatchObject({
    'redis-1': { restart: 'always' },
    'redis-2': { restart: 'always' },
  })
  expect(empty.nodes[0]?.services).toEqual([])
})
