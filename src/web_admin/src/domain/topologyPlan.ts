import { definitions, roleOf, type Compose } from './composeDeployment'
import {
  changeLink,
  planLinks,
  validateDeployment,
  type DeploymentPlan,
  type PeerId,
} from './deploymentPlan'
import type { Unit } from './overview'

export const topologyPlanKey = 'x-wind-hub-link-instances'
const external = new Set<PeerId>(['devices', 'dcems'])
export const editableLinks = planLinks.filter((link) => !link.fixed)

export function topologyRole(unit: Unit, compose: Compose): string {
  const def = definitions(compose)[unit.hostname]
  return def ? roleOf(unit.hostname, def) : unit.id === 'collector' ? 'collector-realtime' : unit.id
}

export function topologyInstances(role: PeerId, units: Unit[], compose: Compose) {
  return units.filter(
    (unit) =>
      (unit.runtime === 'running' || unit.runtime === 'stopped') &&
      topologyRole(unit, compose) === role,
  )
}

export function instanceIdentity(unit: Unit, compose: Compose) {
  // Include management address: reusing a hostname for a different host is not the same instance.
  return JSON.stringify([
    unit.hostId,
    compose.nodes.find((node) => node.hostname === unit.hostId)?.address,
    unit.hostname,
  ])
}

export function linkBindings(compose: Compose): Record<string, unknown> {
  const value = compose.doc[topologyPlanKey]
  return value && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {}
}

export function editTopologyLink(
  compose: Compose,
  plan: DeploymentPlan,
  units: Unit[],
  id: string,
  enabled: boolean,
  from: string,
  to: string,
  draft = false,
): Compose {
  const link = editableLinks.find((entry) => entry.id === id)
  if (!link) throw Error('仅可编辑受支持的可选连接。')
  const exists = (role: PeerId, value: string) =>
    external.has(role)
      ? value === role
      : topologyInstances(role, units, compose).some(
          (unit) => instanceIdentity(unit, compose) === value,
        )
  if (!exists(link.from, from) || !exists(link.to, to))
    throw Error('请选择已安装且可确认身份的模块实例。')
  const group = id === 'dcems-g1' || id === 'g1-command'
  const links = changeLink(plan, id, enabled)
  if (enabled && !links.includes(id)) throw Error('所选连接的上下游不完整。')
  const bindings = { ...linkBindings(compose) }
  const keys = group ? ['dcems-g1', 'g1-command'] : [id]
  for (const key of keys) delete bindings[key]
  if (enabled && group) {
    const gateway = id === 'dcems-g1' ? to : from
    const command =
      id === 'g1-command'
        ? to
        : topologyInstances('commander', units, compose).map((unit) =>
            instanceIdentity(unit, compose),
          )[0]
    if (!command) throw Error('DCEMS 控制链需要已安装的 Commander。')
    bindings['dcems-g1'] = { from: 'dcems', to: gateway }
    bindings['g1-command'] = { from: gateway, to: command }
  } else if (enabled) bindings[id] = { from, to }
  const validation = validateDeployment({ ...plan, links })
  if (!draft && validation.length) throw Error(validation[0])
  return {
    ...compose,
    doc: { ...compose.doc, 'x-wind-hub-links': links, [topologyPlanKey]: bindings },
  }
}
