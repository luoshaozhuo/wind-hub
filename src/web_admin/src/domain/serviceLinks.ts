import { definitions, roleOf, type Compose } from './composeDeployment'
import {
  defaultDeployment,
  deploymentRoles,
  isRole,
  planLinks,
  trimPlanLinks,
  validateDeployment,
  type DeploymentPlan,
  type PeerId,
  type PlanLink,
} from './deploymentPlan'
import { editTopologyLink, instanceIdentity, linkBindings, topologyRole } from './topologyPlan'
import { currentEdgeState, type Overview, type Reachability, type Unit } from './overview'

export const serviceRoutes = planLinks.filter(
  (r) => !r.fixed && (isRole(r.from) || r.from === 'dcems') && (isRole(r.to) || r.to === 'devices'),
)
export const routeKind = (r: PlanLink) => (r.label.startsWith('控制') ? 'control' : 'data')
export const routePort = (r: PlanLink) => (routeKind(r) === 'control' ? '控制' : '数据')
export function servicePlan(compose: Compose, seeded: boolean): DeploymentPlan {
  const defs = definitions(compose)
  const assigned = compose.nodes.flatMap((n) => n.services.map((id) => roleOf(id, defs[id]!)))
  const roles = deploymentRoles.map(([role]) => role).filter((role) => assigned.includes(role))
  const stored = compose.doc['x-wind-hub-links']
  const links = Array.isArray(stored)
    ? stored.filter((row): row is string => typeof row === 'string')
    : seeded
      ? defaultDeployment().plan.links
      : []
  return { roles, links: trimPlanLinks({ roles, links }) }
}
const roleOfEndpoint = (id: string): PeerId | undefined =>
  id === 'field' ? 'devices' : id === 'dcems' ? 'dcems' : undefined
const installed = (u: Unit) => u.runtime === 'running' || u.runtime === 'stopped'
export type CanvasPeer = {
  id: string
  role: PeerId
  title: string
  detail: string
  editable: boolean
  runtime?: Unit['runtime']
  endpoint?: boolean
}
export function canvasPeers(
  data: Overview,
  compose: Compose,
  includePlanned = false,
): CanvasPeer[] {
  return [
    ...data.units
      .filter(
        (u) =>
          (includePlanned || u.runtime !== 'not-installed') &&
          topologyRole(u, compose) !== 'configuration',
      )
      .map((u) => ({
        id: u.id,
        role: topologyRole(u, compose) as PeerId,
        title: u.title,
        detail: u.hostId,
        editable: installed(u) && isRole(topologyRole(u, compose) as PeerId),
        runtime: u.runtime,
      })),
    ...data.endpoints.flatMap((e) => {
      const role = roleOfEndpoint(e.id)
      return role
        ? [{ id: e.id, role, title: e.title, detail: '外部端点', editable: true, endpoint: true }]
        : []
    }),
  ]
}
export function routeBetween(source: string, target: string, peers: CanvasPeer[]) {
  const a = peers.find((p) => p.id === source),
    b = peers.find((p) => p.id === target)
  return a && b ? serviceRoutes.find((r) => r.from === a.role && r.to === b.role) : undefined
}
export type CanvasLink = {
  id: string
  from: string
  to: string
  kind: 'control' | 'data'
  editable: boolean
  state: Reachability
  label: string
}
export function canvasLinks(
  compose: Compose,
  plan: DeploymentPlan,
  data: Overview,
  includePlanned = false,
): CanvasLink[] {
  const peers = canvasPeers(data, compose, includePlanned)
  const bindings = linkBindings(compose)
  const getPeer = (role: PeerId, binding?: string) => {
    const candidates = peers.filter((p) => p.role === role)
    if (!binding)
      return candidates.length === 1 ? candidates[0] : candidates.find((p) => p.id === role)
    return candidates.find((p) =>
      p.endpoint
        ? binding === p.role
        : data.units.some((u) => u.id === p.id && instanceIdentity(u, compose) === binding),
    )
  }
  const collect: CanvasLink[] = []
  const add = (
    id: string,
    from: string,
    to: string,
    kind: 'control' | 'data',
    editable: boolean,
    label: string,
  ) => {
    if (collect.some((link) => link.from === from && link.to === to && link.kind === kind)) return
    const planned = peers.some(
      (p) => (p.id === from || p.id === to) && p.runtime === 'not-installed',
    )
    const found = planned
      ? undefined
      : data.edges.find((e) => e.from === from && e.to === to && e.kind === kind)
    collect.push({
      id,
      from,
      to,
      kind,
      editable,
      label,
      state: found ? (currentEdgeState(found, data) ?? 'not-checked') : 'not-checked',
    })
  }
  // Configured routes own their coordinates/identity; a removed route must never be redrawn from observations.
  for (const route of planLinks) {
    if (!route.fixed && !plan.links.includes(route.id)) continue
    const binding = bindings[route.id] as { from?: string; to?: string } | undefined
    const a = getPeer(route.from, binding?.from),
      b = getPeer(route.to, binding?.to)
    if (a && b)
      add(
        route.id,
        a.id,
        b.id,
        routeKind(route),
        serviceRoutes.some((r) => r.id === route.id) && a.editable && b.editable,
        route.label,
      )
  }
  // Keep read-only observed paths not represented by a configurable route.
  for (const edge of data.edges) {
    if (edge.kind === 'config') continue
    const a = peers.find((p) => p.id === edge.from),
      b = peers.find((p) => p.id === edge.to)
    if (!a || !b || a.runtime === 'not-installed' || b.runtime === 'not-installed') continue
    if (planLinks.some((r) => r.from === a.role && r.to === b.role && routeKind(r) === edge.kind))
      continue
    add(edge.id, edge.from, edge.to, edge.kind, false, '观测链路')
  }
  return collect
}

export function serviceLinkChange(
  compose: Compose,
  plan: DeploymentPlan,
  units: Unit[],
  source: string,
  target: string,
  enabled: boolean,
  kind?: string,
  endpoints: Overview['endpoints'] = [],
  draft = false,
) {
  if (source === target) throw Error('不能将服务连接到自身。')
  const peers = canvasPeers({ units, endpoints, edges: [], hosts: [] }, compose)
  const a = peers.find((p) => p.id === source),
    b = peers.find((p) => p.id === target)
  if (!a || !b) throw Error('只能连接当前风场已安装的服务或已登记的端点。')
  const route = routeBetween(source, target, peers)
  if (!route || (kind && kind !== routePort(route) && !route.label.startsWith(kind)))
    throw Error('不支持这个方向或端口类型。')
  if (!a.editable || !b.editable) throw Error('端点当前不可编辑，请确认实例状态。')
  if (plan.links.includes(route.id) === enabled)
    throw Error(enabled ? '这条线已经连接。点击连线可查看或移除。' : '这条连接尚未配置。')
  const identity = (p: CanvasPeer) =>
    p.endpoint
      ? p.role
      : instanceIdentity(
          units.find((u) => u.id === p.id)!,
          compose,
        )
  return editTopologyLink(compose, plan, units, route.id, enabled, identity(a), identity(b), draft)
}
export function applyServiceChanges(
  compose: Compose,
  plan: DeploymentPlan,
  data: Overview,
  changes: { source: string; target: string; enabled: boolean }[],
) {
  if (!changes.length) throw Error('没有待保存的更改。')
  let next = compose,
    config = plan
  for (const change of changes) {
    next = serviceLinkChange(
      next,
      config,
      data.units,
      change.source,
      change.target,
      change.enabled,
      undefined,
      data.endpoints,
      true,
    )
    config = { ...config, links: next.doc['x-wind-hub-links'] as string[] }
  }
  const previous = validateDeployment(plan)
  const issues = validateDeployment(config).filter((issue) => !previous.includes(issue))
  if (issues.length) throw Error(issues[0])
  return next
}
