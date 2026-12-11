import { describe, expect, it } from 'vitest'
import { exportCompose, parseCompose, sampleCompose } from '../src/domain/composeDeployment'
import { defaultDeployment, type DeploymentPlan } from '../src/domain/deploymentPlan'
import type { Overview, Unit } from '../src/domain/overview'
import {
  applyServiceChanges,
  canvasLinks,
  serviceLinkChange,
  servicePlan,
  serviceRoutes,
} from '../src/domain/serviceLinks'

const compose = sampleCompose()
const unit = (id: string, hostId: string): Unit => ({
  id,
  hostname: id,
  hostId,
  title: id,
  runtime: 'running',
  networks: [],
  info: [],
  health: null,
  telemetry: null,
  manageable: true,
  deleteSupported: true,
})
const units = [
  unit('sink', 'host-04'),
  unit('gateway-g1', 'host-06'),
  unit('commander', 'host-08'),
  unit('gateway-g2', 'host-07'),
  unit('kafka', 'host-09'),
]
const plan: DeploymentPlan = {
  roles: ['sink', 'gateway-g1', 'commander', 'gateway-g2'],
  links: defaultDeployment().plan.links,
}
describe('business link rules', () => {
  it('uses the same directed rules for remove and add, keeping other routes', () => {
    const removed = serviceLinkChange(compose, plan, units, 'sink', 'gateway-g1', false)
    const links = removed.doc['x-wind-hub-links'] as string[]
    expect(links).not.toContain('sink-g1')
    expect(links).toContain('sink-kafka')
    expect(
      serviceLinkChange(removed, { ...plan, links }, units, 'sink', 'gateway-g1', true, '实时').doc[
        'x-wind-hub-links'
      ],
    ).toContain('sink-g1')
  })
  it('rejects reverse, duplicate, incompatible and middleware connections', () => {
    expect(serviceRoutes.some((r) => r.to === 'kafka')).toBe(false)
    expect(() => serviceLinkChange(compose, plan, units, 'sink', 'gateway-g1', true)).toThrow(
      '已经连接',
    )
    expect(() => serviceLinkChange(compose, plan, units, 'gateway-g1', 'sink', true)).toThrow(
      '不支持',
    )
    expect(() =>
      serviceLinkChange(compose, plan, units, 'sink', 'gateway-g1', true, '控制'),
    ).toThrow('不支持')
    expect(() => serviceLinkChange(compose, plan, units, 'sink', 'kafka', true)).toThrow('不支持')
    expect(() => serviceLinkChange(compose, plan, units, 'sink', 'missing', true)).toThrow('已安装')
  })
})

it('adds an initially free on-diagram route, projects it after apply, and never resurrects a removed observed route', () => {
  const data: Overview = {
    hosts: [],
    units,
    endpoints: [{ id: 'field', title: '现场设备', peers: [] }],
    edges: [
      {
        id: 'legacy-sink-g1',
        from: 'sink',
        to: 'gateway-g1',
        kind: 'data',
        path: '',
        state: 'reachable',
      },
    ],
  }
  const next = applyServiceChanges(compose, plan, data, [
    { source: 'commander', target: 'field', enabled: true },
    { source: 'commander', target: 'gateway-g2', enabled: false },
    { source: 'sink', target: 'gateway-g1', enabled: false },
  ])
  const roundTrip = parseCompose(exportCompose(next))
  const configured = canvasLinks(roundTrip, servicePlan(roundTrip, true), data)
  expect(configured).toEqual(
    expect.arrayContaining([
      expect.objectContaining({ from: 'commander', to: 'field', state: 'not-checked' }),
    ]),
  )
  expect(configured.some((link) => link.from === 'sink' && link.to === 'gateway-g1')).toBe(false)
  expect(configured.some((link) => link.from === 'commander' && link.to === 'gateway-g2')).toBe(
    false,
  )
})

it('does not apply a draft that removes the only Commander target', () => {
  const data: Overview = { hosts: [], units, endpoints: [], edges: [] }
  expect(() =>
    applyServiceChanges(compose, plan, data, [
      { source: 'commander', target: 'gateway-g2', enabled: false },
    ]),
  ).toThrow('Commander 至少')
})
