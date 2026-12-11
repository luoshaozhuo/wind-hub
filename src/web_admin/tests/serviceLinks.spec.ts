import { describe, expect, it } from 'vitest'
import { sampleCompose } from '../src/domain/composeDeployment'
import { defaultDeployment, type DeploymentPlan } from '../src/domain/deploymentPlan'
import type { Unit } from '../src/domain/overview'
import { serviceLinkChange, serviceRoutes } from '../src/domain/serviceLinks'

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
      '已存在',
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
