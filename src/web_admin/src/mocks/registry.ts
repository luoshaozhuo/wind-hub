import { scopedInventory, type Inventory } from '../native-config/inventory'
import {
  readCompose as stored,
  definitions,
  roleOf,
  repeatable,
  checkMockHost,
  type Compose,
} from '../domain/composeDeployment'
import type { Overview } from '../domain/overview'
import type { ServerObservation } from '../api/deployment'
let inventory: Inventory | undefined
export function setRegistry(value: Inventory | undefined) {
  inventory = value
}
export function registry(farm: string) {
  return farm && inventory ? scopedInventory(inventory, farm) : undefined
}
export function permitted(farm: string, host: string, id: string, role: string) {
  const resources = registry(farm)
  if (!resources) return true
  const service = resources.instances.find((i) => i.id === id)
  return repeatable(role)
    ? !!service && service.server === host && service.kind === role && service.managed
    : !service
}
export function validAssignments(farm: string, plan: Compose) {
  const resources = registry(farm)
  if (!resources) return true
  const managed = resources.servers.filter((s) => s.managed)
  return (
    plan.nodes.length === managed.length &&
    managed.every((s) => plan.nodes.some((n) => n.hostname === s.id && n.address === s.address)) &&
    plan.nodes.every((n) =>
      n.services.every((id) => {
        const def = definitions(plan)[id]
        return def && permitted(farm, n.hostname, id, roleOf(id, def))
      }),
    )
  )
}
export function readCompose(farm = ''): Compose {
  const plan = stored(farm)
  const resources = registry(farm)
  if (!resources) return plan
  const nodes = resources.servers
    .filter((s) => s.managed)
    .map((s) => {
      const original = plan.nodes.find((n) => n.hostname === s.id && n.address === s.address)
      const services =
        original?.services.filter((id) =>
          permitted(farm, s.id, id, roleOf(id, definitions(plan)[id]!)),
        ) ?? []
      return { hostname: s.id, address: s.address, services }
    })
  return { ...plan, nodes }
}
export function observeServers(farm: string, view: Overview): ServerObservation[] | undefined {
  const resources = registry(farm)
  return resources?.servers.map((s) => {
    const ping =
      !s.address.endsWith('.invalid') && checkMockHost({ hostname: s.id, address: s.address }).ping
    return {
      id: s.id,
      address: s.address,
      managed: s.managed,
      ping,
      services: resources.instances
        .filter((i) => i.server === s.id)
        .map((i) => {
          const runtime = view.units.find((u) => u.hostId === s.id && u.hostname === i.id)?.runtime
          // ICMP filtering and connection refusal are independent in the mock.
          const tcp = i.managed
            ? runtime === 'unknown'
              ? null
              : runtime === 'running'
            : !s.address.endsWith('.251') && !s.address.endsWith('.invalid')
          return {
            id: i.id,
            kind: i.kind,
            port: i.port,
            host: i.alias || s.address,
            managed: i.managed,
            tcp,
          }
        }),
    }
  })
}
