import { describe, expect, it } from 'vitest'
import {
  candidateError,
  changeLink,
  currentPlanLinks,
  defaultDeployment,
  deploymentHost,
  deploymentRoles,
  trimPlanLinks,
  validateDeployment,
  type DeploymentRole,
} from '../src/domain/deploymentPlan'

describe('single-host deployment plan', () => {
  it('keeps inventory distinct and rejects duplicate hosts or invalid IPs', () => {
    const { registered } = defaultDeployment()
    expect(registered.map((host) => host.hostname)).not.toContain(deploymentHost.hostname)
    const hosts = [deploymentHost, ...registered]
    expect(candidateError({ hostname: 'HOST-01', address: '192.0.2.51' }, hosts)).toContain(
      '主机名',
    )
    expect(
      candidateError({ hostname: 'host-08', address: deploymentHost.address }, hosts),
    ).toContain('IP')
    expect(candidateError({ hostname: 'host-08', address: '192.0.2.999' }, hosts)).toContain('IPv4')
    expect(candidateError({ hostname: 'host-08', address: '192.0.2.51' }, hosts)).toBe('')
  })
  it('uses Compose roles once and keeps the Collector input locked to devices', () => {
    const { plan } = defaultDeployment()
    expect(validateDeployment(plan)).toEqual([])
    expect(new Set(deploymentRoles.map(([id]) => id)).size).toBe(deploymentRoles.length)
    expect(plan.roles.filter((role) => role.startsWith('collector'))).toEqual([
      'collector-reliable',
    ])
    const role = 'collector-reliable'
    expect(
      currentPlanLinks(plan).find(({ to, label }) => to === role && label.includes('采集')),
    ).toMatchObject({ from: 'devices', fixed: true })
    expect(validateDeployment({ ...plan, roles: [...plan.roles, 'sink'] })[0]).toContain('最多一个')
    expect(validateDeployment({ ...plan, links: [...plan.links, 'sink-tdengine'] })[0]).toContain(
      '未获支持',
    )
  })
  it('keeps both ends of a link in sync and enforces dependency boundaries', () => {
    const { plan } = defaultDeployment()
    const toggled = { ...plan, links: changeLink(plan, 'sink-redis', false) }
    expect(currentPlanLinks(toggled).some(({ id }) => id === 'sink-redis')).toBe(false)
    expect(validateDeployment(toggled)).toEqual([])
    expect(changeLink(plan, 'dcems-g1', false)).not.toContain('g1-command')
    expect(
      validateDeployment({ ...plan, links: plan.links.filter((id) => !id.startsWith('sink-')) })[0],
    ).toContain('Sink')
    const roles: DeploymentRole[] = plan.roles.filter((role) => role !== 'commander')
    const links = trimPlanLinks({ roles, links: plan.links })
    expect(links).not.toContain('dcems-g1')
    expect(validateDeployment({ roles, links })[0]).toContain('EnergyManager')
    expect(currentPlanLinks(plan).find(({ id }) => id === 'storage-db')).toMatchObject({
      from: 'storage',
      to: 'tdengine',
      fixed: true,
    })
  })
})
