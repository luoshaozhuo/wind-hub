import { type Compose } from './composeDeployment'
import { isRole, planLinks, type DeploymentPlan } from './deploymentPlan'
import { editTopologyLink, instanceIdentity, topologyRole } from './topologyPlan'
import type { Unit } from './overview'

export const serviceRoutes = planLinks.filter((r) => !r.fixed && isRole(r.from) && isRole(r.to))

export function serviceLinkChange(
  compose: Compose,
  plan: DeploymentPlan,
  units: Unit[],
  source: string,
  target: string,
  enabled: boolean,
  kind?: string,
) {
  if (source === target) throw Error('不能将服务连接到自身。')
  const installed = (id: string) =>
    units.find((u) => u.id === id && ['running', 'stopped'].includes(u.runtime))
  const from = installed(source),
    to = installed(target)
  if (!from || !to) throw Error('只能连接当前风场已安装的服务。')
  const route = serviceRoutes.find(
    (r) => r.from === topologyRole(from, compose) && r.to === topologyRole(to, compose),
  )
  if (!route || (kind && !route.label.startsWith(kind))) throw Error('不支持这个方向或端口类型。')
  if (plan.links.includes(route.id) === enabled)
    throw Error(enabled ? '这条连接已存在。' : '这条连接尚未配置。')
  return editTopologyLink(
    compose,
    plan,
    units,
    route.id,
    enabled,
    instanceIdentity(from, compose),
    instanceIdentity(to, compose),
  )
}
