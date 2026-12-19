import { dump, load } from 'js-yaml'
import { candidateError, deploymentRoles, type RegisteredHost } from './deploymentPlan'
import type { Overview, Unit } from './overview'

const infra = {
  nats: 'nats:2',
  kafka: 'apache/kafka:3.9.0',
  redis: 'redis:7',
  tdengine: 'tdengine/tdengine:3.3.6.0',
}
export const roles = [
  ['configuration', 'Configuration'],
  ...deploymentRoles,
  ['nats', 'NATS'],
  ['kafka', 'Kafka'],
  ['redis', 'Redis'],
  ['tdengine', 'TDengine'],
] as const
export const isModuleRole = (value: unknown): value is Role =>
  roles.some(([role]) => role === value)
export type Role = (typeof roles)[number][0]
export type Node = RegisteredHost & { services: string[] }
type MapValue = Record<string, unknown>
export type Compose = { doc: MapValue; nodes: Node[]; baseline: string }
export const images = ['wind-hub:0.1.0', 'wind-hub:0.2.0-rc.1'] as const
const extension = 'x-wind-hub-deployment'
const key = 'wind-hub:compose-mock-v1'
const roleNames = new Map<string, string>(roles)
export const roleName = (role: string) => roleNames.get(role) ?? role
const map = (value: unknown): value is MapValue =>
  !!value && typeof value === 'object' && !Array.isArray(value)
const own = (value: object, key: string) => Object.prototype.hasOwnProperty.call(value, key)
const identifier = /^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}$/
export const repeatable = (role: string) => own(infra, role)
export const definitions = (plan: Compose) => plan.doc.services as Record<string, MapValue>
export function roleOf(name: string, def: MapValue) {
  const role = def['x-wind-hub-role']
  return typeof role === 'string' && roleNames.has(role) ? role : name
}
const newService = (role: Role, baseline: string) => ({
  restart: 'always',
  image: repeatable(role) ? infra[role as keyof typeof infra] : baseline || '${WINDHUB_IMAGE}',
  'x-wind-hub-role': role,
})
const seedRows = [
  ['configuration'],
  ['collector-realtime', 'nats'],
  ['collector-reliable'],
  ['sink', 'redis'],
  ['storage', 'tdengine'],
  ['gateway-g1'],
  ['gateway-g2', 'data-generator'],
  ['energy-manager', 'commander'],
  ['kafka', 'redis-host-09', 'energy-evaluator'],
  [],
]
function sampleNodes(): Node[] {
  return seedRows.map((services, i) => ({
    hostname: 'host-' + String(i + 1).padStart(2, '0'),
    address: '192.168.10.' + (20 + i),
    services: [...services],
  }))
}
export function sampleCompose(): Compose {
  return {
    nodes: sampleNodes(),
    baseline: images[0],
    doc: {
      name: 'wind-hub-mock',
      services: {
        ...Object.fromEntries(roles.map(([role]) => [role, newService(role, images[0])])),
        'redis-host-09': newService('redis', images[0]),
      },
    },
  }
}
function validate(plan: Compose) {
  const defs = definitions(plan)
  const entries = Object.entries(defs)
  if (!entries.length || entries.length > 100) throw Error('Compose 需要包含 1–100 个服务。')
  if (plan.nodes.length > 100) throw Error('主机数量不能超过 100 台。')
  const instances = new Set<string>(),
    serviceIds = new Set<string>(),
    assigned = new Set<string>()
  for (const [name, def] of entries) {
    if (!identifier.test(name) || !map(def)) throw Error('服务名称或声明无效。')
    const role = roleOf(name, def)
    if (roleNames.has(name) && role !== name) throw Error('服务不能覆盖已知的 wind-hub 角色。')
    if (roleNames.has(role) && !repeatable(role)) {
      const deploy = map(def.deploy) ? def.deploy : {}
      if (
        instances.has(role) ||
        (def.scale !== undefined && def.scale !== 1) ||
        (deploy.replicas !== undefined && deploy.replicas !== 1) ||
        deploy.mode === 'global'
      )
        throw Error(roleName(role) + ' 只允许一个实例。')
      instances.add(role)
      const id = map(def.environment)
        ? def.environment.SERVICE_ID
        : Array.isArray(def.environment)
          ? def.environment
              .find((v): v is string => typeof v === 'string' && v.startsWith('SERVICE_ID='))
              ?.slice(11)
          : undefined
      if (typeof id === 'string' && id && !id.includes('${')) {
        if (serviceIds.has(id)) throw Error('wind-hub Service ID 重复。')
        serviceIds.add(id)
      }
    }
    if (def.image !== undefined && typeof def.image !== 'string') throw Error('镜像引用无效。')
  }
  const existing: RegisteredHost[] = []
  for (const n of plan.nodes) {
    if (
      !map(n) ||
      typeof n.hostname !== 'string' ||
      typeof n.address !== 'string' ||
      !Array.isArray(n.services)
    )
      throw Error('主机分配格式无效。')
    const issue = candidateError(n, existing)
    if (issue) throw Error(issue)
    existing.push(n)
    for (const service of n.services) {
      if (typeof service !== 'string' || !own(defs, service) || assigned.has(service))
        throw Error('主机分配有重复或未知服务。')
      assigned.add(service)
    }
  }
}
function checkPlain(
  v: unknown,
  active = new WeakSet<object>(),
  count = { left: 15000 },
  depth = 0,
) {
  if (--count.left < 0 || depth > 30) throw Error('Compose 结构过深或过大。')
  if (v === null || ['string', 'number', 'boolean'].includes(typeof v)) return
  if (!v || typeof v !== 'object' || v instanceof Date || v instanceof Uint8Array || active.has(v))
    throw Error('Compose 含有不支持的值或循环引用。')
  active.add(v)
  for (const [k, val] of Object.entries(v)) {
    if (['__proto__', 'prototype', 'constructor'].includes(k))
      throw Error('Compose 含有不支持的字段。')
    checkPlain(val, active, count, depth + 1)
  }
  active.delete(v)
}
function required(plan: Compose) {
  return [
    ...new Set(
      Object.entries(definitions(plan)).flatMap(([name, def]) => {
        const role = roleOf(name, def)
        return roleNames.has(role) && !repeatable(role)
          ? [typeof def.image === 'string' ? def.image : '']
          : []
      }),
    ),
  ]
}
export function baselineStatus(plan: Compose) {
  const refs = required(plan)
  if (!plan.baseline) return '未校核'
  return images.some((i) => i === plan.baseline) && refs.length === 1 && refs[0] === plan.baseline
    ? '通过'
    : '未通过'
}
export function parseCompose(text: string, fallback: Node[] = []): Compose {
  if (text.length > 262144) throw Error('文件超过 256 KiB。')
  let value: unknown
  try {
    value = load(text, { maxDepth: 30 })
  } catch {
    throw Error('无法解析 Compose YAML，请检查格式或重复字段。')
  }
  checkPlain(value)
  if (!map(value) || !map(value.services)) throw Error('Compose 必须包含 services。')
  const meta = value[extension]
  if (own(value, extension) && (!map(meta) || !Array.isArray(meta.hosts)))
    throw Error('主机分配格式无效。')
  const doc = { ...value }
  delete doc[extension]
  const plan: Compose = {
    doc,
    nodes: map(meta) ? (meta.hosts as Node[]) : fallback.map((n) => ({ ...n, services: [] })),
    baseline: '',
  }
  validate(plan)
  const refs = required(plan)
  plan.baseline = refs.length === 1 ? (images.find((i) => i === refs[0]) ?? '') : ''
  return plan
}
export function exportCompose(plan: Compose) {
  validate(plan)
  return (
    '# Mock 清单：x-wind-hub-deployment 是主机分配元数据，Docker Compose 不会据此远程调度。\n' +
    dump({ ...plan.doc, [extension]: { hosts: plan.nodes } }, { lineWidth: 110 })
  )
}
const storageKey = (farm: string) => (farm ? key + ':' + encodeURIComponent(farm) : key)
const volatile = new Map<string, Compose>()
const emptyCompose = (): Compose => ({ doc: { services: {} }, nodes: [], baseline: '' })
export function readCompose(farm = '') {
  const stored = volatile.get(farm)
  if (stored) return stored
  try {
    const data = sessionStorage.getItem(storageKey(farm))
    if (data) {
      const { yaml, baseline, emptyHosts } = JSON.parse(data)
      const plan = yaml ? parseCompose(yaml) : emptyCompose()
      if (!yaml && Array.isArray(emptyHosts)) {
        const registered: RegisteredHost[] = []
        for (const n of emptyHosts) {
          if (
            registered.length >= 100 ||
            !map(n) ||
            typeof n.hostname !== 'string' ||
            typeof n.address !== 'string'
          )
            throw Error('主机分配格式无效。')
          const host = { hostname: n.hostname, address: n.address }
          if (candidateError(host, registered)) throw Error('主机分配格式无效。')
          registered.push(host)
          plan.nodes.push({ ...host, services: [] })
        }
      }
      if (typeof baseline === 'string') plan.baseline = baseline
      return plan
    }
  } catch {
    /* fall back to the default for this farm */
  }
  return farm ? emptyCompose() : sampleCompose()
}
export function saveCompose(plan: Compose, farm = '', requirePersistence = false) {
  if (!requirePersistence) volatile.set(farm, plan)
  try {
    sessionStorage.setItem(
      storageKey(farm),
      JSON.stringify(
        Object.keys(definitions(plan)).length
          ? { yaml: exportCompose(plan), baseline: plan.baseline }
          : { emptyHosts: plan.nodes, baseline: plan.baseline },
      ),
    )
    if (requirePersistence) volatile.set(farm, plan)
    return true
  } catch {
    return false
  }
}
export function canAdd(plan: Compose, host: string, role: Role) {
  const defs = definitions(plan)
  return !plan.nodes.some(
    (n) =>
      (!repeatable(role) || n.hostname === host) &&
      n.services.some((s) => roleOf(s, defs[s]!) === role),
  )
}
export function pendingService(
  plan: Compose,
  units: readonly Unit[],
  hostname: string,
  role: Role,
) {
  const defs = definitions(plan)
  return units.find(
    (unit) =>
      unit.hostId === hostname &&
      unit.runtime === 'not-installed' &&
      defs[unit.hostname] &&
      roleOf(unit.hostname, defs[unit.hostname]!) === role,
  )
}
export function addModule(plan: Compose, host: string, role: Role, instance?: string): Compose {
  if (!instance && !canAdd(plan, host, role)) throw Error('此模块已分配，不可重复添加。')
  if (!plan.nodes.some((n) => n.hostname === host)) throw Error('主机不存在。')
  const defs = definitions(plan),
    used = new Set(plan.nodes.flatMap((n) => n.services))
  if (
    instance &&
    (!repeatable(role) ||
      used.has(instance) ||
      (own(defs, instance) && roleOf(instance, defs[instance]!) !== role))
  )
    throw Error('实例标识冲突。')
  const existing = Object.entries(defs).find(
    ([name, def]) =>
      (!instance || name === instance) && !used.has(name) && roleOf(name, def) === role,
  )
  const prefix = own(defs, role) ? role + '-' + host : role
  let name = instance ?? existing?.[0] ?? prefix,
    index = 1
  if (!existing) while (own(defs, name)) name = prefix + '-' + index++
  const next = {
    ...plan,
    doc: {
      ...plan.doc,
      services: { ...defs, [name]: existing?.[1] ?? newService(role, plan.baseline) },
    },
    nodes: plan.nodes.map((n) =>
      n.hostname === host ? { ...n, services: [...n.services, name] } : n,
    ),
  }
  validate(next)
  return next
}
export function removeModule(plan: Compose, host: string, service: string): Compose {
  return {
    ...plan,
    nodes: plan.nodes.map((node) =>
      node.hostname === host
        ? { ...node, services: node.services.filter((name) => name !== service) }
        : node,
    ),
  }
}

export function nextMockHost(nodes: readonly RegisteredHost[]): RegisteredHost {
  const used = new Set(nodes.map((node) => node.hostname.toLowerCase()))
  const ips = new Set(nodes.map((node) => node.address))
  let suffix = 1
  while (used.has('host-' + String(suffix).padStart(2, '0'))) suffix++
  let octet = 11
  while (ips.has('192.0.2.' + octet)) octet++
  return { hostname: 'host-' + String(suffix).padStart(2, '0'), address: '192.0.2.' + octet }
}

export type HostStatus = 'ready' | 'ssh' | 'engine' | 'offline'
export function checkMockHost(node: RegisteredHost) {
  const ping = node.address !== '192.168.10.28' && !node.address.endsWith('.250')
  const ssh = ping && node.address !== '192.168.10.23'
  const engine = !ssh
    ? 'unchecked'
    : node.address.endsWith('.249')
      ? 'missing'
      : node.address === '192.168.10.24' || node.address.endsWith('.248')
        ? 'unavailable'
        : 'ready'
  return { ping, ssh, engine } as const
}
export function hostStatus(node: RegisteredHost): HostStatus {
  const { ping, ssh, engine } = checkMockHost(node)
  return !ping ? 'offline' : !ssh ? 'ssh' : engine !== 'ready' ? 'engine' : 'ready'
}
const seed = sampleNodes()
export const runtimeId = (role: string) => (role === 'collector-realtime' ? 'collector' : role)
export const instanceKey = (host: string, address: string, service: string) =>
  JSON.stringify([host, address, service])
export function projectOverview(
  base: Overview,
  plan: Compose,
  at: string,
  seeded = true,
): Overview {
  const defs = definitions(plan)
  const hosts = plan.nodes.map((n) => {
    const state = hostStatus(n)
    const observed =
      seeded && n.hostname === 'host-01' && n.address === '192.168.10.20'
        ? base.hosts.find((host) => host.id === n.hostname && host.address === n.address)
        : undefined
    const resources = base.mockHostResources?.find(
      (host) => host.id === n.hostname && host.address === n.address,
    )?.sample
    return {
      ...observed,
      resources,
      id: n.hostname,
      address: n.address,
      managementReachability: (state === 'ready'
        ? 'reachable'
        : state === 'offline'
          ? 'unreachable'
          : 'not-checked') as 'reachable' | 'unreachable' | 'not-checked',
      observationReachability: (state === 'offline' ? 'unreachable' : 'reachable') as
        'reachable' | 'unreachable',
      sampledAt: state !== 'offline' ? at : '',
      usage: observed?.usage ?? { cpu: 0, memory: 0, disk: 0 },
      firewall: observed?.firewall ?? { backend: '未检测', rules: '未检测' },
      listening: observed?.listening ?? [],
      published: observed?.published ?? [],
      docker: (state === 'ready' ? 'running' : 'unknown') as 'running' | 'unknown',
      networks: observed?.networks ?? [],
    }
  })
  const units: Unit[] = plan.nodes.flatMap((n) =>
    n.services.map((service) => {
      const role = roleOf(service, defs[service]!)
      const raw = base.units.find((u) => u.id === runtimeId(role))
      const original =
        seeded &&
        seed.some(
          (x) =>
            x.hostname === n.hostname && x.address === n.address && x.services.includes(service),
        )
      // Host-04 has an independent Mock observation source even when SSH is down.
      const available = hostStatus(n) !== 'offline'
      const id =
        original && service !== 'redis-host-09' ? runtimeId(role) : service + '@' + n.hostname
      return {
        id,
        title: roleName(role),
        hostId: n.hostname,
        hostname: service,
        networks: original && available ? (raw?.networks ?? []) : [],
        runtime: available
          ? (base.mockInstanceStates?.[instanceKey(n.hostname, n.address, service)] ??
            (original && raw ? raw.runtime : 'not-installed'))
          : 'unknown',
        mockInstallId: base.mockInstallIds?.[instanceKey(n.hostname, n.address, service)],
        manageable: true,
        deleteSupported: true,
        deleteUninstalled: true,
        telemetry: null,
        info: [
          { label: '服务角色', value: role },
          { label: 'Compose 服务', value: service },
        ],
        health: original && available ? (raw?.health ?? null) : null,
      }
    }),
  )
  const known = new Set([...base.endpoints.map((x) => x.id), ...units.map((x) => x.id)])
  return {
    hosts,
    units,
    endpoints: base.endpoints,
    edges: base.edges
      .filter((e) => known.has(e.from) && known.has(e.to))
      .map((edge) =>
        [edge.from, edge.to].some((id) =>
          units.find((unit) => unit.id === id && unit.runtime !== 'running'),
        )
          ? { ...edge, state: 'not-checked' as const }
          : edge,
      ),
  }
}
