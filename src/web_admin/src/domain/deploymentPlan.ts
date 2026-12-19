import { validAddress } from '../native-config/inventory'
// Compose service roles, not Gateway-internal protocol server instances.
export const deploymentRoles = [
  ['collector-realtime', 'Collector · 实时'],
  ['collector-reliable', 'Collector · 可靠'],
  ['sink', 'Sink'],
  ['storage', 'Storage'],
  ['commander', 'Commander'],
  ['energy-manager', 'EnergyManager'],
  ['energy-evaluator', 'Energy Evaluator'],
  ['gateway-g1', 'Gateway G1'],
  ['gateway-g2', 'Gateway G2'],
  ['data-generator', 'Data Generator'],
] as const
export type DeploymentRole = (typeof deploymentRoles)[number][0]
export type RegisteredHost = { hostname: string; address: string }
export const deploymentHost: RegisteredHost = { hostname: 'host-01', address: '192.168.10.20' }

const endpointLabels = {
  devices: '现场设备 / 已配置协议设备',
  dcems: 'DCEMS',
  nats: 'NATS / JetStream',
  kafka: 'Kafka',
  redis: 'Redis',
  tdengine: 'TDengine',
  configuration: 'Configuration',
} as const
export type PeerId = DeploymentRole | keyof typeof endpointLabels
export type PlanLink = {
  id: string
  from: PeerId
  to: PeerId
  label: string
  fixed: boolean
}
export const planLinks: readonly PlanLink[] = [
  {
    id: 'device-rt',
    from: 'devices',
    to: 'collector-realtime',
    label: '实时 · 设备采集',
    fixed: true,
  },
  {
    id: 'device-rel',
    from: 'devices',
    to: 'collector-reliable',
    label: '可靠 · 设备采集',
    fixed: true,
  },
  { id: 'rt-nats', from: 'collector-realtime', to: 'nats', label: '实时 · NATS Core', fixed: true },
  {
    id: 'rel-nats',
    from: 'collector-reliable',
    to: 'nats',
    label: '可靠 · JetStream',
    fixed: true,
  },
  { id: 'nats-sink', from: 'nats', to: 'sink', label: '数据 · 实时／可靠输入', fixed: true },
  { id: 'sink-redis', from: 'sink', to: 'redis', label: '实时 · 最新值', fixed: false },
  { id: 'sink-g1', from: 'sink', to: 'gateway-g1', label: '实时 · 工业测量', fixed: false },
  { id: 'sink-kafka', from: 'sink', to: 'kafka', label: '可靠 · 历史投递', fixed: false },
  {
    id: 'kafka-evaluation',
    from: 'kafka',
    to: 'energy-evaluator',
    label: '业务值 · 实时评价',
    fixed: true,
  },
  { id: 'kafka-storage', from: 'kafka', to: 'storage', label: '可靠 · 历史消费', fixed: true },
  { id: 'storage-db', from: 'storage', to: 'tdengine', label: '数据 · 持久化', fixed: true },
  {
    id: 'redis-energy',
    from: 'redis',
    to: 'energy-manager',
    label: '数据 · 设备反馈',
    fixed: true,
  },
  {
    id: 'energy-command',
    from: 'energy-manager',
    to: 'commander',
    label: '控制 · 指令接口',
    fixed: true,
  },
  {
    id: 'command-devices',
    from: 'commander',
    to: 'devices',
    label: '控制 · 现场设备',
    fixed: false,
  },
  {
    id: 'command-g2',
    from: 'commander',
    to: 'gateway-g2',
    label: '控制 · 仿真协议设备',
    fixed: false,
  },
  { id: 'g1-dcems', from: 'gateway-g1', to: 'dcems', label: '数据 · 厂站测量', fixed: true },
  { id: 'dcems-g1', from: 'dcems', to: 'gateway-g1', label: '控制 · 厂站入口', fixed: false },
  { id: 'g1-command', from: 'gateway-g1', to: 'commander', label: '控制 · 下发接口', fixed: false },
  { id: 'dg-g2', from: 'data-generator', to: 'gateway-g2', label: '数据 · 仿真变量', fixed: true },
  {
    id: 'g2-devices',
    from: 'gateway-g2',
    to: 'devices',
    label: '数据 · 仿真协议设备',
    fixed: true,
  },
]
export type DeploymentPlan = { roles: DeploymentRole[]; links: string[] }
export type DeploymentDraft = { registered: RegisteredHost[]; plan: DeploymentPlan }
const storageKey = 'wind-hub:single-host-deployment-v1'
const roleNames = new Map<PeerId, string>(deploymentRoles)
export const peerName = (id: PeerId) =>
  roleNames.get(id) ?? endpointLabels[id as keyof typeof endpointLabels]
export const isRole = (id: PeerId): id is DeploymentRole => roleNames.has(id)
export const roleForUnit = (id: string) => (id === 'collector' ? 'collector-realtime' : id)
const seededLinks = ['sink-redis', 'sink-g1', 'sink-kafka', 'command-g2', 'dcems-g1', 'g1-command']

export function defaultDeployment(): DeploymentDraft {
  return {
    registered: [{ hostname: 'host-02', address: '192.168.10.21' }],
    plan: {
      roles: deploymentRoles.map(([id]) => id).filter((id) => id !== 'data-generator'),
      links: [...seededLinks],
    },
  }
}

export function linkAvailable(link: PlanLink, roles: readonly DeploymentRole[]) {
  return [link.from, link.to].every((id) => !isRole(id) || roles.includes(id))
}

export function currentPlanLinks(plan: DeploymentPlan): PlanLink[] {
  const shared: PlanLink[] = plan.roles.map((role) => ({
    id: 'configuration-' + role,
    from: 'configuration',
    to: role,
    label: '依赖 · 共享配置',
    fixed: true,
  }))
  return [
    ...planLinks.filter(
      (link) => linkAvailable(link, plan.roles) && (link.fixed || plan.links.includes(link.id)),
    ),
    ...shared,
  ]
}

export function trimPlanLinks(plan: DeploymentPlan) {
  const controlReady = plan.roles.includes('gateway-g1') && plan.roles.includes('commander')
  return plan.links.filter(
    (id) =>
      (controlReady || (id !== 'dcems-g1' && id !== 'g1-command')) &&
      planLinks.some((link) => link.id === id && !link.fixed && linkAvailable(link, plan.roles)),
  )
}

export function validateDeployment(plan: DeploymentPlan): string[] {
  if (new Set(plan.roles).size !== plan.roles.length || plan.roles.some((id) => !isRole(id)))
    return ['每个 Compose 服务角色最多一个，且必须来自模块清单。']
  if (
    new Set(plan.links).size !== plan.links.length ||
    trimPlanLinks(plan).length !== plan.links.length
  )
    return ['存在重复、未获支持或对端未纳入部署计划的连接。']
  const errors: string[] = []
  if (plan.roles.includes('sink') && !plan.links.some((id) => id.startsWith('sink-')))
    errors.push('Sink 至少保留一个受支持的输出：Redis、Gateway G1 或 Kafka。')
  if (plan.roles.includes('commander') && !plan.links.some((id) => id.startsWith('command-')))
    errors.push('Commander 至少需要一个目标：现场设备或 Gateway G2。')
  if (plan.roles.includes('energy-manager') && !plan.roles.includes('commander'))
    errors.push('EnergyManager 必须与 Commander 一同列入计划。')
  if (plan.roles.includes('data-generator') && !plan.roles.includes('gateway-g2'))
    errors.push('Data Generator 的仿真输出需要 Gateway G2。')
  if (plan.links.includes('dcems-g1') !== plan.links.includes('g1-command'))
    errors.push('DCEMS 控制需要完整的 DCEMS → Gateway G1 → Commander 链路；两段须同时启用或关闭。')
  return errors
}

export function changeLink(plan: DeploymentPlan, id: string, enabled: boolean): string[] {
  const group = id === 'dcems-g1' || id === 'g1-command' ? ['dcems-g1', 'g1-command'] : [id]
  return trimPlanLinks({
    roles: plan.roles,
    links: [
      ...new Set([...plan.links.filter((key) => !group.includes(key)), ...(enabled ? group : [])]),
    ],
  })
}

export function candidateError(candidate: RegisteredHost, existing: RegisteredHost[]) {
  const ipParts = candidate.address.split('.')
  if (!/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(candidate.hostname))
    return '请输入有效主机名，仅支持字母、数字和连字符。'
  if (
    !validAddress(candidate.address) ||
    (/^[\d.]+$/.test(candidate.address) &&
      (Number(ipParts[0]) === 0 || Number(ipParts[0]) === 127 || Number(ipParts[0]) >= 224))
  )
    return '请输入有效的管理 IPv4 地址或主机名。'
  if (existing.some((host) => host.hostname.toLowerCase() === candidate.hostname.toLowerCase()))
    return '此主机名已登记。'
  if (existing.some((host) => host.address === candidate.address)) return '此管理 IP 已登记。'
  return ''
}

export function readDeployment(): DeploymentDraft {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey) ?? 'null') as DeploymentDraft | null
    if (saved && Array.isArray(saved.registered) && validateDeployment(saved.plan).length === 0)
      return saved
  } catch {
    // Fresh preview when session storage is unavailable.
  }
  return defaultDeployment()
}

export function saveDeployment(value: DeploymentDraft): boolean {
  try {
    sessionStorage.setItem(storageKey, JSON.stringify(value))
    return true
  } catch {
    return false
  }
}
