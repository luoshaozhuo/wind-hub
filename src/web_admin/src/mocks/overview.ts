import { paginate } from './pagination'
import { authorize, once, failure as rejectRequest } from './authorization'
import { taskHandlers, clearTasks } from './taskRuntime'
import { readCompose, validAssignments, permitted, observeServers, registry } from './registry'
import { servicePlan } from '../domain/serviceLinks'
import { mockHostRegistration } from '../domain/hostRegistration'
import { nextMockHost, type Node } from '../domain/composeDeployment'
import { http, HttpResponse } from 'msw'
import { demoHostTrend, hostTrendWindowMs, hostTrendSampleMs } from './hostLoadTrend'
import {
  canOperateUnit,
  displayRuntime,
  formatUnitTelemetry,
  getHostReachability,
  getHostObservation,
  type Lifecycle,
  type HostResources,
  type HostLoadSample,
  type Unit,
  type UnitTelemetry,
  LOG_TAIL,
  type Edge,
  type Log,
  type Network,
  type Overview,
  type Runtime,
} from '../domain/overview'

import {
  images,
  checkMockHost,
  type Compose,
  repeatable,
  sampleCompose,
  projectOverview,
  instanceKey,
  saveCompose,
  removeModule,
  addModule,
  hostStatus,
  isModuleRole,
  pendingService,
} from '../domain/composeDeployment'
import { deploymentHost, readDeployment, roleForUnit } from '../domain/deploymentPlan'

const deploymentPath = '*/api/v1/deployment'
async function digest(farm: string, plan: Compose) {
  const bytes = new TextEncoder().encode(JSON.stringify([farm, plan]))
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (b) =>
    b.toString(16).padStart(2, '0'),
  ).join('')
}
async function snapshotResponse(farm: string) {
  const state = deploymentSnapshot(farm)
  return HttpResponse.json({ ...state, plan_digest: await digest(farm, state.compose) })
}
export function deploymentSnapshot(farm: string) {
  const compose = readCompose(farm)
  const view = projectOverview(
    readFarmSnapshot(farm, true),
    compose,
    new Date().toISOString(),
    !farm,
  )
  // Mock readiness is sampled separately from the saved deployment plan.
  for (const unit of view.units) {
    if (
      unit.runtime === 'running' &&
      !unit.health &&
      view.hosts.some((h) => h.id === unit.hostId && h.observationReachability === 'reachable')
    ) {
      unit.health = {
        summary: 'READY',
        sampledAt: new Date().toISOString(),
        checks: [{ label: 'Mock 服务就绪检查', value: 'READY', tone: 'success' }],
      }
    }
  }
  return {
    ...view,
    servers: observeServers(farm, view),
    compose,
    plan: servicePlan(compose, !farm),
    suggestion: nextMockHost(compose.nodes),
    images: [...images],
    checks: Object.fromEntries(
      compose.nodes.map((n) => [n.hostname, { ...checkMockHost(n), status: hostStatus(n) }]),
    ),
  }
}
const base = '*/api/v1/admin/runtime/overview'
const sampledAt = new Date().toISOString()
const networks: Network[] = [
  { name: 'windhub', driver: 'bridge', address: '172.28.10.0/24' },
  { name: 'device_field', driver: 'macvlan' },
  { name: 'plant_control', driver: 'macvlan' },
]
const modules = [
  ['collector', 'Collector · 实时', 11],
  ['collector-reliable', 'Collector · 可靠', 12],
  ['sink', 'Sink', 23],
  ['redis', 'Redis', 24],
  ['nats', 'NATS / JetStream', 25],
  ['gateway-g2', 'Gateway G2', 26],
  ['data-generator', 'Data Generator', 27],
  ['storage', 'Storage', 31],
  ['tdengine', 'TDengine', 32],
  ['kafka', 'Kafka', 33],
  ['gateway-g1', 'Gateway G1', 34],
  ['commander', 'Commander', 35],
  ['energy-manager', 'EnergyManager', 36],
  ['energy-evaluator', 'Energy Evaluator', 38],
  ['configuration', 'Configuration', 37],
] as const
const metricProfiles: Record<
  string,
  readonly [label: string, unit: string, center: number, spread: number]
> = {
  collector: ['采集速率', '条/s', 1240, 110],
  'collector-reliable': ['采集速率', '条/s', 1120, 90],
  sink: ['投递速率', '条/s', 1170, 90],
  redis: ['操作速率', '次/s', 920, 70],
  nats: ['消息速率', '条/s', 1510, 140],
  'gateway-g2': ['接收速率', '帧/s', 168, 19],
  'data-generator': ['生成速率', '条/s', 1280, 130],
  storage: ['写入速率', '行/s', 290, 25],
  tdengine: ['写入速率', '行/s', 295, 22],
  kafka: ['消息速率', '条/s', 1180, 100],
  'gateway-g1': ['转发速率', '帧/s', 166, 17],
  commander: ['指令处理', '条/min', 16, 5],
  'energy-evaluator': ['评价速率', '条/s', 410, 20],
  'energy-manager': ['策略计算', '次/min', 56, 12],
  configuration: ['配置请求', '次/min', 19, 7],
}
const sampleSteps = [0, 2, 4, 1, -2, -4, -1, 3, 5, 1, -3, -5] as const
const sampleStep = (tick: number, phase = 0) =>
  sampleSteps[(((tick + phase) % sampleSteps.length) + sampleSteps.length) % sampleSteps.length]!
const sampleTick = (time: string) => Math.floor((Date.parse(time) - Date.parse(sampledAt)) / 1000)
function simulateTelemetry(id: string, time: string): UnitTelemetry | null {
  const profile = metricProfiles[id]
  if (!profile) return null
  const [label, unit, center, spread] = profile
  const phase = id.length + id.charCodeAt(0)
  return {
    label,
    unit,
    value: center + Math.round((spread * sampleStep(sampleTick(time), phase)) / 5),
    sampledAt: time,
  }
}
const middleware = new Set<string>(['redis', 'nats', 'kafka', 'tdengine'])
const logEntries: Record<string, Log[]> = {}
const logCache = new Map<string, Log[]>()
const archiveKey = (key: string) => 'wind-hub.mock.logs.v1:' + key
function readLogs(key: string): Log[] {
  const cached = logCache.get(key)
  if (cached) return cached
  try {
    const rows = JSON.parse(sessionStorage.getItem(archiveKey(key)) ?? '[]')
    if (
      Array.isArray(rows) &&
      rows.every((row) => typeof row?.time === 'string' && typeof row.message === 'string')
    ) {
      logCache.set(key, rows)
      return rows
    }
  } catch {
    /* Session storage can be unavailable. */
  }
  return []
}
function saveLogs(key: string, rows: Log[]) {
  logCache.set(key, rows)
  try {
    sessionStorage.setItem(archiveKey(key), JSON.stringify(rows))
  } catch {
    /* Keep this session's in-memory tail. */
  }
}
const instanceStates: Record<string, Runtime> = {}
let logSequence = 0
const healthChecks = new Map<string, NonNullable<Unit['health']>['checks']>()
const recheckAt = new Map<string, number>()
const edge = (
  id: string,
  from: string,
  to: string,
  path: string,
  x: number,
  y: number,
  state: Edge['state'] = 'reachable',
  kind: Edge['kind'] = 'data',
): Edge => ({ id, from, to, path, labelX: x, labelY: y, state, kind })
const snapshot: Overview = {
  mockInstanceStates: instanceStates,
  hosts: [
    {
      id: deploymentHost.hostname,
      address: deploymentHost.address,
      managementReachability: 'reachable',
      sampledAt,
      usage: { cpu: 32, memory: 48, disk: 61 },
      firewall: { backend: 'iptables', rules: '规则已加载' },
      listening: ['22/tcp'],
      published: [],
      docker: 'running',
      networks: [...networks],
    },
  ],
  units: modules.map(([id, title, ip]) => {
    const isMiddleware = middleware.has(id)
    const runtime: Runtime = id === 'data-generator' ? 'not-installed' : 'running'
    const attachments = [{ ...networks[0]!, address: `172.28.10.${ip}` }]
    if (id === 'gateway-g1' || id === 'gateway-g2') {
      const n = id === 'gateway-g1' ? 2 : 1
      attachments.push({ ...networks[n]!, address: `192.168.${n + 19}.10` })
    }
    const checks =
      id === 'sink'
        ? [
            { label: 'Kafka 投递任务', value: '等待状态', tone: 'info' as const },
            { label: 'Redis 投递任务', value: '运行中', tone: 'success' as const },
          ]
        : id === 'collector' || id === 'collector-reliable'
          ? [{ label: 'NATS 发布', value: '就绪', tone: 'success' as const }]
          : id === 'gateway-g1' || id === 'gateway-g2'
            ? [{ label: '工业协议监听实例', value: '就绪', tone: 'success' as const }]
            : []
    healthChecks.set(id, checks)
    if (!isMiddleware && runtime === 'running') {
      const entries = ['服务初始化', '配置已加载', '运行状态已更新', '已就绪']
      logEntries[id] = Array.from({ length: 14 }, (_, n) => ({
        id: id + '-seed-' + n,
        time: new Date(Date.parse(sampledAt) - n * 8000).toISOString(),
        level: 'INFO',
        message: n > 9 ? '服务启动中' : entries[n % entries.length]!,
      }))
    }
    return {
      id,
      title,
      hostId: deploymentHost.hostname,
      hostname: roleForUnit(id),
      networks: attachments,
      runtime,
      manageable: !isMiddleware && id !== 'configuration',
      deleteSupported: !isMiddleware && id !== 'configuration',
      telemetry: runtime === 'running' ? simulateTelemetry(id, sampledAt) : null,
      info:
        isMiddleware || runtime === 'not-installed'
          ? []
          : [
              { label: '服务 ID', value: roleForUnit(id) },
              { label: '软件版本', value: '0.1.0' },
              { label: '接口版本', value: '1' },
            ],
      health:
        isMiddleware || runtime === 'not-installed'
          ? null
          : { summary: '就绪', sampledAt: sampledAt, checks },
    }
  }),
  endpoints: [
    {
      id: 'field',
      title: '现场设备',
      peers: [
        { label: 'WTG-01', state: 'reachable' },
        { label: 'WTG-02', state: 'reachable' },
        { label: 'WTG-03', state: 'unreachable' },
      ],
    },
    { id: 'dcems', title: 'DCEMS', peers: [{ label: 'DCEMS', state: 'reachable' }] },
  ],
  edges: [
    {
      id: 'field-g2',
      from: 'field',
      to: 'gateway-g2',
      kind: 'data',
      path: 'M168 220H201',
      labelX: 184,
      labelY: 188,
    },
    edge('g2-collector', 'gateway-g2', 'collector', 'M315 220H345', 330, 188),
    edge('g2-collector-reliable', 'gateway-g2', 'collector-reliable', 'M258 189V110H336', 297, 97),
    edge('collector-reliable-nats', 'collector-reliable', 'nats', 'M464 110H559V189', 506, 97),
    edge('collector-nats', 'collector', 'nats', 'M455 220H486', 470, 188),
    edge('nats-sink', 'nats', 'sink', 'M632 220H663', 648, 188),
    edge('sink-kafka', 'sink', 'kafka', 'M705 189V106H736', 705, 93, 'not-checked'),
    edge('kafka-evaluation', 'kafka', 'energy-evaluator', 'M736 106H664', 700, 76),
    edge('kafka-storage', 'kafka', 'storage', 'M842 106H876', 859, 74),
    edge('storage-td', 'storage', 'tdengine', 'M988 106H1015', 1001, 74),
    edge('sink-redis', 'sink', 'redis', 'M747 220H816', 781, 188, 'not-checked'),
    edge('sink-g1', 'sink', 'gateway-g1', 'M705 251V342H806', 754, 329),
    edge('g1-dcems', 'gateway-g1', 'dcems', 'M932 342H1012', 972, 328),
    edge(
      'dcems-g1',
      'dcems',
      'gateway-g1',
      'M1071 373V427H869V373',
      974,
      414,
      'not-checked',
      'control',
    ),
    edge(
      'g1-commander',
      'gateway-g1',
      'commander',
      'M837 373V392H548',
      696,
      379,
      'not-checked',
      'control',
    ),
    edge(
      'commander-g2',
      'commander',
      'gateway-g2',
      'M416 392H258V251',
      331,
      379,
      'not-checked',
      'control',
    ),
    edge(
      'g2-field',
      'gateway-g2',
      'field',
      'M230 251V308H90V251',
      160,
      296,
      'not-checked',
      'control',
    ),
    edge(
      'energy-commander',
      'energy-manager',
      'commander',
      'M482 479V423',
      539,
      453,
      'reachable',
      'control',
    ),
  ],
}

// Overview and the configuration workbench project the same Mock instances.
export function findMockUnit(id: string) {
  return snapshot.units.find((unit) => unit.id === id)
}

export function mockUnitState(unit: Unit) {
  return displayRuntime(unit.runtime, getHostReachability(snapshot.hosts, unit.hostId))
}

function readSnapshot(recordRetry = false): Overview {
  const now = Date.now()
  const time = new Date(now).toISOString()
  for (const host of snapshot.hosts) {
    if (host.managementReachability !== 'reachable') {
      if (recordRetry && host.managementReachability === 'unreachable') host.lastRetryAt = time
      continue
    }
    const tick = sampleTick(time)
    host.sampledAt = time
    host.usage = {
      cpu: 32 + 2 * sampleStep(tick),
      memory: 48 + sampleStep(tick, 3),
      disk: 61 + Math.round(sampleStep(tick, 6) / 2),
    }
  }
  for (const unit of snapshot.units) {
    if (unit.runtime !== 'running' || mockUnitState(unit) !== 'running') continue
    const deadline = recheckAt.get(unit.id)
    if (deadline !== undefined && now >= deadline) {
      recheckAt.delete(unit.id)
      unit.health = { summary: '就绪', sampledAt: time, checks: healthChecks.get(unit.id) ?? [] }
    } else if (deadline === undefined && unit.health) {
      unit.health.sampledAt = time
    }
    if (!recheckAt.has(unit.id)) unit.telemetry = simulateTelemetry(unit.id, time)
  }
  return snapshot
}

export function mockLifecycle(id: string, action: Lifecycle): string | undefined {
  const unit = findMockUnit(id)
  if (!unit || !canOperateUnit(unit, action)) return '当前状态不允许此操作。'
  if (typeof window !== 'undefined') {
    const observed = projectOverview(snapshot, readCompose(), new Date().toISOString())
    if (
      !canOperateUnit(
        observed.units.find((row) => row.id === id),
        action,
      )
    )
      return '该服务未分配到可管理主机，或运行状态不允许此操作。'
  } else if (
    (action === 'install' || action === 'start') &&
    !readDeployment().plan.roles.some((role) => role === roleForUnit(id))
  )
    return '此角色未列入当前单机部署计划。'
  if (getHostReachability(snapshot.hosts, unit.hostId) !== 'reachable')
    return '未确认宿主机可达，暂不可操作。'
  updateSeed(unit, action)
}

function updateSeed(unit: Unit, action: Lifecycle, desired?: Runtime) {
  const id = unit.id
  unit.telemetry = null
  unit.runtime =
    desired ?? (action === 'delete' ? 'not-installed' : action === 'stop' ? 'stopped' : 'running')
  if (action === 'delete') unit.info = []
  if (action === 'install') {
    unit.info = [
      { label: '服务 ID', value: roleForUnit(id) },
      { label: '软件版本', value: '0.1.0' },
      { label: '接口版本', value: '1' },
    ]
  }
  if (unit.runtime === 'running') {
    recheckAt.set(id, Date.now() + 2400)
    unit.health = {
      summary: '待复检',
      sampledAt: null,
      checks: (healthChecks.get(id) ?? []).map(({ label }) => ({
        label,
        value: '待检测',
        tone: 'info',
      })),
    }
  } else {
    recheckAt.delete(id)
    unit.health = null
  }
  logEntries[id] = [
    {
      id: id + '-operation-' + ++logSequence,
      time: new Date().toISOString(),
      level: 'INFO',
      message: {
        install: desired === 'stopped' ? '已安装，待启动' : '已部署并启动',
        start: '已启动',
        stop: '已停止',
        delete: '模拟删除实例（保留数据）',
      }[action],
    },
    ...(logEntries[id] ?? []),
  ].slice(0, 100)
  for (const edge of snapshot.edges) {
    if (edge.kind !== 'config' && (edge.from === id || edge.to === id)) edge.state = 'not-checked'
  }
}

function latestLogs(id: string): Log[] {
  let rows = logEntries[id] ?? []
  const unit = findMockUnit(id)
  const observedAt = Math.floor(Date.now() / 1000) * 1000
  if (
    unit &&
    mockUnitState(unit) === 'running' &&
    !recheckAt.has(id) &&
    (!rows[0] || Date.parse(rows[0].time) < observedAt)
  ) {
    const time = new Date(observedAt).toISOString()
    const metric = simulateTelemetry(id, time)
    if (metric) {
      rows = [
        {
          id: id + '-sample-' + observedAt,
          time,
          level: 'INFO',
          message: 'Mock ' + metric.label + ' ' + formatUnitTelemetry(metric),
        },
        ...rows,
      ].slice(0, 100)
      logEntries[id] = rows
    }
  }
  return rows.slice(0, LOG_TAIL)
}

// Scope is carried by every request, not read from the active selector after an await.
const farmStates = new Map<string, Record<string, Runtime>>()
const farmInstallIds = new Map<string, Record<string, string>>()
const runtimeStorageKey = (farm: string) => 'wind-hub.mock.instances.v1:' + encodeURIComponent(farm)
function instanceRuntime(farm: string) {
  if (!farmStates.has(farm)) {
    let saved: { states?: Record<string, Runtime>; installs?: Record<string, string> } = {}
    try {
      saved = JSON.parse(sessionStorage.getItem(runtimeStorageKey(farm)) ?? '{}') ?? {}
    } catch {
      /* default */
    }
    farmStates.set(farm, saved.states ?? {})
    farmInstallIds.set(farm, saved.installs ?? {})
  }
  return { states: farmStates.get(farm)!, installs: farmInstallIds.get(farm)! }
}
const lastHostResources = new Map<string, HostResources>()
const hostTrendHistory = new Map<string, HostLoadSample[]>()
const demoHosts = new Set(
  sampleCompose().nodes.map(({ hostname, address }) => hostname + '/' + address),
)

function readFarmSnapshot(farm: string, retry = false): Overview {
  const original = !farm ? readSnapshot(retry) : undefined
  const { states, installs } = instanceRuntime(farm)
  const current = new Date().toISOString()
  const tick = sampleTick(current)
  const mockHostResources = readCompose(farm).nodes.flatMap((node) => {
    const previous = original?.hosts.find(
      (host) => host.id === node.hostname && host.address === node.address,
    )
    const key = JSON.stringify([farm, node.hostname, node.address])
    const phase =
      Number(node.address.slice(node.address.lastIndexOf('.') + 1)) || node.hostname.length
    if (hostStatus(node) !== 'offline') {
      const at = Date.parse(current)
      const load = (t: number): HostLoadSample => {
        const step = sampleTick(new Date(t).toISOString())
        return {
          at: t,
          cpu: previous
            ? 32 + 2 * sampleStep(step)
            : 23 + (phase % 16) + 2 * sampleStep(step, phase),
          memory: previous
            ? 48 + sampleStep(step, 3)
            : 39 + (phase % 21) + sampleStep(step, phase + 3),
        }
      }
      const latest = load(at)
      const seededHost = !farm && demoHosts.has(node.hostname + '/' + node.address)
      let history: HostLoadSample[]
      if (seededHost) history = demoHostTrend(at, load)
      else {
        history = (hostTrendHistory.get(key) ?? []).filter(
          (point) => point.at >= at - hostTrendWindowMs,
        )
        const last = history[history.length - 1]
        if (!last || at - last.at >= hostTrendSampleMs) history.push(latest)
        hostTrendHistory.set(key, history)
      }
      lastHostResources.set(key, {
        sampledAt: current,
        cpu: latest.cpu,
        memory: latest.memory,
        disk:
          previous?.usage?.disk ?? 38 + (phase % 30) + Math.round(sampleStep(tick, phase + 6) / 2),
        rxMbps: (64 + (phase % 45) + 5 * sampleStep(tick, phase + 1)) / 10,
        txMbps: (36 + (phase % 32) + 3 * sampleStep(tick, phase + 7)) / 10,
        trend: history[history.length - 1]?.at === at ? history : [...history, latest],
      })
    }
    const sample = lastHostResources.get(key)
    return sample ? [{ id: node.hostname, address: node.address, sample }] : []
  })
  return original
    ? {
        ...original,
        mockHostResources,
        mockInstallIds: installs,
        mockInstanceStates: { ...original.mockInstanceStates, ...states },
      }
    : {
        hosts: [],
        units: [],
        endpoints: [],
        edges: [],
        mockInstanceStates: states,
        mockInstallIds: installs,
        mockHostResources,
      }
}
function findInstance(id: string, farm: string) {
  const observed = projectOverview(
    readFarmSnapshot(farm),
    readCompose(farm),
    new Date().toISOString(),
    !farm,
  )
  const unit = observed.units.find((row) => row.id === id)
  const host = observed.hosts.find((row) => row.id === unit?.hostId)
  return unit && host
    ? { unit, host, key: JSON.stringify([farm, instanceKey(host.id, host.address, unit.hostname)]) }
    : undefined
}

function instanceOperation(id: string, address: string, action: Lifecycle, farm: string) {
  const target = findInstance(id, farm)
  if (!target || target.host.address !== address) return '模块分配已变化，请重新选择。'
  if (target.host.managementReachability !== 'reachable') return '主机未就绪，暂不可操作。'
  if (!canOperateUnit(target.unit, action)) return '当前模块状态不允许此操作。'
  const next: Runtime =
    action === 'delete' ? 'not-installed' : action === 'start' ? 'running' : 'stopped'
  const base = !farm && findMockUnit(id)
  if (base) updateSeed(base, action, next)
  else
    saveLogs(
      target.key,
      [
        {
          id: 'deployment-' + Date.now() + '-' + ++logSequence,
          time: new Date().toISOString(),
          level: 'INFO',
          message: {
            install: '已安装，待启动',
            start: '已启动',
            stop: '已停止',
            delete: '模拟删除实例（保留数据）',
          }[action],
        },
        ...readLogs(target.key),
      ].slice(0, ARCHIVE_LIMIT),
    )
  // Canonical fixtures are synchronised through updateSeed so other Mock views keep the same state.
  const { states, installs } = instanceRuntime(farm)
  const key = instanceKey(target.host.id, address, target.unit.hostname)
  states[key] = next
  if (next !== 'running') clearTasks(farm, target.unit.id)
  if (action === 'install') installs[key] = crypto.randomUUID()
  try {
    sessionStorage.setItem(runtimeStorageKey(farm), JSON.stringify({ states, installs }))
  } catch {
    /* keep the current observation in this preview session */
  }
  if (action === 'delete')
    saveCompose(removeModule(readCompose(farm), target.host.id, target.unit.hostname), farm)
}

// The archive reads previously observed records; it does not synthesize a live
// sample on query. Baseline fixtures are anchored to the start of this preview.
const ARCHIVE_LIMIT = 100
const archivedExamples = [
  [75, 'INFO', '已自动恢复，服务继续运行'],
  [115, 'WARN', '处理延迟超过演示阈值，稍后重试'],
  [180, 'ERROR', '演示错误：处理请求超时'],
  [240, 'INFO', '配置已加载，服务就绪'],
] as const
function historicalRows(search: URLSearchParams) {
  const farm = search.get('farm_id') ?? ''
  const host = search.get('host') ?? ''
  const unitId = search.get('unit') ?? ''
  const level = search.get('level') ?? ''
  const keyword = search.get('keyword')?.trim().toLocaleLowerCase() ?? ''
  const bound = (name: string, fallback: number) => {
    const value = search.get(name)
    return value ? Date.parse(value) : fallback
  }
  const start = bound('start', -Infinity)
  const end = bound('end', Infinity)
  const compose = readCompose(farm)
  const seed = farm ? [] : sampleCompose().nodes
  const overview = projectOverview(readFarmSnapshot(farm), compose, sampledAt, !farm)
  return overview.units
    .filter(
      (unit) =>
        unit.runtime !== 'not-installed' &&
        (!host || unit.hostId === host) &&
        (!unitId || unit.id === unitId),
    )
    .flatMap((unit) => {
      const address = overview.hosts.find((row) => row.id === unit.hostId)?.address
      if (!address) return []
      const key = JSON.stringify([farm, instanceKey(unit.hostId, address, unit.hostname)])
      const observed = readLogs(key)
      const seededUnit = seed.some(
        (node) =>
          node.hostname === unit.hostId &&
          node.address === address &&
          node.services.includes(unit.hostname),
      )
      const original = seededUnit ? (logEntries[unit.id] ?? []) : []
      const examples: Log[] = seededUnit
        ? archivedExamples.map(([minutes, level, message]) => ({
            id: unit.id + '-archive-' + minutes,
            time: new Date(Date.parse(sampledAt) - minutes * 60000).toISOString(),
            level,
            message,
          }))
        : []
      return [...observed, ...original, ...examples]
        .filter((row) => {
          const time = Date.parse(row.time)
          return (
            time >= start &&
            time < end &&
            (!level || row.level === level) &&
            (!keyword || row.message.toLocaleLowerCase().includes(keyword))
          )
        })
        .map((row) => ({ ...row, host: unit.hostId, module: unit.hostname }))
    })
    .sort((a, b) => Date.parse(b.time) - Date.parse(a.time))
}

export const overviewHandlers = [
  ...taskHandlers(deploymentSnapshot),
  http.post('*/api/v1/admin/runtime/registration', async ({ request }) => {
    const { farm, node, previous } = (await request.json()) as {
      farm: string
      node: Node
      previous?: string
    }
    return HttpResponse.json(
      mockHostRegistration(
        node,
        readCompose(farm).nodes.filter((n) => n.hostname !== previous),
      ),
    )
  }),
  http.get(
    deploymentPath,
    ({ request }) =>
      authorize(request) ??
      snapshotResponse(new URL(request.url).searchParams.get('farm_id') ?? ''),
  ),
  http.post(deploymentPath + '/plans', ({ request }) => saveOrExecute(request, false)),
  http.post(deploymentPath + '/actions', ({ request }) => saveOrExecute(request, true)),
  http.get(base, ({ request }) =>
    HttpResponse.json(readFarmSnapshot(new URL(request.url).searchParams.get('farm') ?? '', true)),
  ),
  http.get('*/api/v1/logs', ({ request }) => {
    const params = new URL(request.url).searchParams
    if (!params.has('farm_id')) return
    return authorize(request) ?? paginate(request, historicalRows(params))
  }),
  http.get(`${base}/logs/:id`, ({ params }) => HttpResponse.json(latestLogs(String(params.id)))),
  http.get(`${base}/instance-logs/:id`, ({ params, request }) => {
    const farm = new URL(request.url).searchParams.get('farm') ?? ''
    const id = String(params.id),
      target = findInstance(id, farm)
    if (!target) return HttpResponse.json([])
    if (!farm && findMockUnit(id)) return HttpResponse.json(latestLogs(id))
    const rows = readLogs(target.key)
    const second = Math.floor(Date.now() / 1000) * 1000
    if (
      target.unit.runtime !== 'running' ||
      getHostObservation([target.host], target.host.id) !== 'reachable' ||
      (rows[0] && Date.parse(rows[0].time) >= second)
    )
      return HttpResponse.json(rows.slice(0, LOG_TAIL))
    const time = new Date(second).toISOString()
    const role = target.unit.info.find((row) => row.label === '服务角色')?.value ?? target.unit.id
    const metric = simulateTelemetry(role, time)
    const next = [
      {
        id: target.unit.id + '-sample-' + second,
        time,
        level: 'INFO',
        message: metric
          ? 'Mock ' + metric.label + ' ' + formatUnitTelemetry(metric)
          : 'Mock 运行状态已更新',
      },
      ...rows,
    ].slice(0, ARCHIVE_LIMIT)
    saveLogs(target.key, next)
    return HttpResponse.json(next.slice(0, LOG_TAIL))
  }),
]

function saveOrExecute(request: Request, execute: boolean) {
  return once(request, async () => {
    const {
      farm_id: farm,
      plan_digest,
      plan,
      targets,
      action,
    } = (await request.json()) as {
      farm_id: string
      plan_digest: string
      plan?: Compose
      targets?: { hostname: string; address: string; role: string; instance?: string; id: string }[]
      action?: Lifecycle
    }
    if (typeof farm !== 'string' || !plan_digest) return rejectRequest('缺少风场或计划版本。')
    const previous = readCompose(farm)
    if (
      (await digest(farm, previous)) !== plan_digest ||
      JSON.stringify(previous) !== JSON.stringify(readCompose(farm))
    )
      return rejectRequest('部署计划已变化，请刷新后重试。', 409, 'CONFLICT')
    if (!execute) {
      if (!plan || !Array.isArray(plan.nodes) || targets || action)
        return rejectRequest('部署计划无效。')
      if (!validAssignments(farm, plan))
        return rejectRequest('部署计划含未登记或只读资源。', 409, 'CONFLICT')
      if (!saveCompose(plan, farm, true)) return rejectRequest('部署计划未保存。', 503)
      return snapshotResponse(farm)
    }
    if (plan || !Array.isArray(targets) || targets.length !== 1 || !targets[0])
      return rejectRequest('请指定单一部署对象。')
    const input = targets[0]
    const { id, hostname, address, role } = input
    if (action === 'install') {
      if (id || !hostname || !role) return rejectRequest('缺少安装计划。', 409)
      const original = readCompose(farm)
      const host = original.nodes.find(
        (row) => row.hostname === hostname && row.address === address,
      )
      if (!host || hostStatus(host) !== 'ready' || !isModuleRole(role)) {
        return HttpResponse.json(
          { error: { message: '主机未就绪或模块不可用。' } },
          { status: 409 },
        )
      }
      try {
        const observed = projectOverview(
          readFarmSnapshot(farm),
          original,
          new Date().toISOString(),
          !farm,
        )
        const identity = registry(farm) && repeatable(role) ? input?.instance : undefined
        if (
          registry(farm) &&
          repeatable(role) &&
          (!identity || !permitted(farm, host.hostname, identity, role))
        )
          throw Error('仅允许安装当前主机登记的受管实例。')
        const pending = identity
          ? observed.units.find(
              (u) =>
                u.hostId === host.hostname &&
                u.hostname === identity &&
                u.runtime === 'not-installed',
            )
          : pendingService(original, observed.units, host.hostname, role)
        const next = pending ? original : addModule(original, host.hostname, role, identity)
        if (!validAssignments(farm, next)) throw Error('服务器或实例不允许部署。')
        const service =
          pending?.hostname ??
          next.nodes
            .find((node) => node.hostname === host.hostname)!
            .services.find((name) => !host.services.includes(name))
        const instance = projectOverview(
          readFarmSnapshot(farm),
          next,
          new Date().toISOString(),
          !farm,
        ).units.find((row) => row.hostId === host.hostname && row.hostname === service)
        if (!instance || instance.runtime !== 'not-installed')
          throw Error('已发现相同模块实例，不能重复安装。')
        saveCompose(next, farm)
        const failure = instanceOperation(instance.id, host.address, 'install', farm)
        if (failure) {
          saveCompose(original, farm)
          throw Error(failure)
        }
      } catch (e) {
        return rejectRequest(e instanceof Error ? e.message : '部署失败。', 409, 'CONFLICT')
      }
    } else {
      if (!id || (action !== 'start' && action !== 'stop' && action !== 'delete'))
        return rejectRequest('操作无效。', 409)
      const issue = instanceOperation(id, address, action, farm)
      if (issue) return rejectRequest(issue, 409, 'CONFLICT')
    }
    return HttpResponse.json({
      farm_id: farm,
      action,
      items: [{ id: id ?? input.instance ?? role, state: 'completed' }],
    })
  }, ['管理员'])
}
