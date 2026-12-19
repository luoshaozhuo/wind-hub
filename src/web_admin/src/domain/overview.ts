export type Runtime = 'running' | 'stopped' | 'not-installed' | 'unknown'
export type DisplayRuntime = Runtime | 'unreachable'
export type Reachability = 'reachable' | 'unreachable' | 'not-checked'
export type Check = { label: string; state: Reachability; detail?: string }
export type Network = { name: string; driver: string; address?: string }
export type HostLoadSample = { at: number; cpu: number; memory: number }
export type HostResources = {
  trend?: readonly HostLoadSample[]
  sampledAt: string
  cpu: number
  memory: number
  disk: number
  rxMbps: number
  txMbps: number
}
export type Host = {
  id: string
  address: string
  managementReachability: Reachability
  observationReachability?: Reachability
  lastRetryAt?: string
  sampledAt: string
  usage: { cpu: number; memory: number; disk: number } | null
  resources?: HostResources
  firewall: { backend: string; rules: string }
  listening: string[] | null
  published: string[] | null
  docker: Runtime
  networks: Network[]
}
export const OVERVIEW_REFRESH_MS = 1000

export type UnitTelemetry = { label: string; value: number; unit: string; sampledAt: string }
const telemetryFormatter = new Intl.NumberFormat('zh-CN')
export function formatUnitTelemetry(telemetry: UnitTelemetry) {
  return telemetryFormatter.format(telemetry.value) + ' ' + telemetry.unit
}
export type Unit = {
  id: string
  title: string
  hostId: string
  hostname: string
  networks: Network[]
  runtime: Runtime
  mockInstallId?: string
  manageable: boolean
  deleteSupported: boolean
  deleteUninstalled?: boolean
  telemetry: UnitTelemetry | null
  info: { label: string; value: string }[]
  health: {
    summary: string
    sampledAt: string | null
    checks: { label: string; value: string; tone: 'success' | 'warning' | 'info' }[]
  } | null
}
export type Endpoint = { id: string; title: string; peers: Check[] }
export type Selection = { kind: 'host' | 'unit' | 'endpoint'; id: string }
export type Log = { id: string; time: string; level: string; message: string }
export type Lifecycle = 'install' | 'start' | 'stop' | 'delete'
export type Edge = {
  id: string
  from: string
  to: string
  kind: 'data' | 'control' | 'config'
  path: string
  state?: Reachability
  labelX?: number
  labelY?: number
}
export type Overview = {
  hosts: Host[]
  units: Unit[]
  endpoints: Endpoint[]
  edges: Edge[]
  mockInstanceStates?: Record<string, Runtime>
  mockInstallIds?: Record<string, string>
  mockHostResources?: { id: string; address: string; sample: HostResources }[]
}
export function getHostReachability(hosts: Host[], id: string | undefined): Reachability {
  return hosts.find((host) => host.id === id)?.managementReachability ?? 'not-checked'
}
export function getHostObservation(hosts: Host[], id: string | undefined): Reachability {
  const host = hosts.find((entry) => entry.id === id)
  return host?.observationReachability ?? host?.managementReachability ?? 'not-checked'
}
export function displayRuntime(runtime: Runtime, hostReachability: Reachability): DisplayRuntime {
  if (runtime === 'not-installed' || hostReachability === 'reachable') return runtime
  return hostReachability === 'unreachable' ? 'unreachable' : 'unknown'
}
export function currentEdgeState(edge: Edge, data: Overview): Edge['state'] {
  for (const id of [edge.from, edge.to]) {
    const unit = data.units.find((item) => item.id === id)
    if (unit && getHostObservation(data.hosts, unit.hostId) !== 'reachable') return 'not-checked'
  }
  return edge.state
}
export const LOG_TAIL = 10
const lifecycleByState: Record<Runtime, Lifecycle | null> = {
  running: 'stop',
  stopped: 'start',
  'not-installed': 'install',
  unknown: null,
}
export function canOperateUnit(unit: Unit | undefined, action: Lifecycle): boolean {
  if (!unit?.manageable) return false
  if (action === 'delete')
    return (
      unit.deleteSupported &&
      (unit.runtime === 'stopped' || (unit.runtime === 'not-installed' && !!unit.deleteUninstalled))
    )
  return lifecycleByState[unit.runtime] === action
}
export const runtimeLabel: Record<Runtime, string> = {
  running: '运行中',
  stopped: '已停止',
  'not-installed': '未部署',
  unknown: '未知',
}
export const reachLabel: Record<Reachability, string> = {
  reachable: '正常',
  unreachable: '异常',
  'not-checked': '未检测',
}
export const reachTone = {
  reachable: 'success',
  unreachable: 'danger',
  'not-checked': 'info',
} as const satisfies Record<Reachability, 'success' | 'danger' | 'info'>
export function reachCount(peers: Check[]) {
  return peers.filter((peer) => peer.state === 'reachable').length
}
export function endpointCountLabel(peers: Check[]): string {
  return reachCount(peers) + '/' + peers.length
}
// Layout only. The connection and device health data come from the adapter.
export const topologyNodes = [
  { id: 'field', kind: 'endpoint', x: 90, y: 220, width: 156 },
  { id: 'gateway-g2', kind: 'unit', x: 258, y: 220, width: 114 },
  { id: 'collector', kind: 'unit', x: 400, y: 220, width: 110 },
  { id: 'collector-reliable', kind: 'unit', x: 400, y: 110, width: 128 },
  { id: 'nats', kind: 'unit', x: 559, y: 220, width: 146 },
  { id: 'sink', kind: 'unit', x: 705, y: 220, width: 84 },
  { id: 'energy-evaluator', kind: 'unit', x: 585, y: 106, width: 158 },
  { id: 'kafka', kind: 'unit', x: 789, y: 106, width: 106 },
  { id: 'storage', kind: 'unit', x: 932, y: 106, width: 112 },
  { id: 'tdengine', kind: 'unit', x: 1071, y: 106, width: 112 },
  { id: 'redis', kind: 'unit', x: 869, y: 220, width: 106 },
  { id: 'gateway-g1', kind: 'unit', x: 869, y: 342, width: 126 },
  { id: 'dcems', kind: 'endpoint', x: 1071, y: 342, width: 118 },
  { id: 'commander', kind: 'unit', x: 482, y: 392, width: 132 },
  { id: 'energy-manager', kind: 'unit', x: 482, y: 510, width: 150 },
] as const satisfies (Selection & { x: number; y: number; width: number })[]
