import { http, HttpResponse } from 'msw'
import {
  canOperateUnit,
  LOG_TAIL,
  type Edge,
  type Log,
  type Network,
  type Overview,
  type Runtime,
} from '../domain/overview'

const base = '*/api/v1/ui-preview/overview'
const sampledAt = new Date().toISOString()
const hostSampleTime = (host: number) =>
  host === 1 ? sampledAt : new Date(Date.parse(sampledAt) - 40_000).toISOString()
const networks: Network[] = [
  { name: 'windhub', driver: 'bridge', address: '172.28.10.0/24' },
  { name: 'device_field', driver: 'macvlan' },
  { name: 'plant_control', driver: 'macvlan' },
]
const modules = [
  ['collector', 'Collector', 1, 11],
  ['sink', 'Sink', 1, 23],
  ['redis', 'Redis', 1, 24],
  ['nats', 'NATS / JetStream', 1, 25],
  ['gateway-g2', 'Gateway G2', 1, 26],
  ['data-generator', 'Data Generator', 1, 27],
  ['storage', 'Storage', 2, 31],
  ['tdengine', 'TDengine', 2, 32],
  ['kafka', 'Kafka', 2, 33],
  ['gateway-g1', 'Gateway G1', 2, 34],
  ['commander', 'Commander', 2, 35],
  ['energy-manager', 'EnergyManager', 2, 36],
  ['configuration', 'Configuration', 2, 37],
] as const
const middleware = new Set<string>(['redis', 'nats', 'kafka', 'tdengine'])
const logEntries: Record<string, Log[]> = {}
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
  hosts: [1, 2].map((n) => ({
    id: `host-0${n}`,
    address: `192.168.10.2${n - 1}`,
    managementReachability: n === 1 ? 'reachable' : 'unreachable',
    sampledAt: hostSampleTime(n),
    usage: n === 1 ? { cpu: 32, memory: 48, disk: 61 } : { cpu: 23, memory: 52, disk: 67 },
    firewall: { backend: 'iptables', rules: '规则已加载' },
    listening: ['22/tcp'],
    published: [],
    docker: 'running',
    networks: [networks[0]!, networks[n]!],
  })),
  units: modules.map(([id, title, host, ip]) => {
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
        : id === 'collector'
          ? [{ label: 'NATS 发布', value: '就绪', tone: 'success' as const }]
          : id === 'gateway-g1' || id === 'gateway-g2'
            ? [{ label: '工业协议监听实例', value: '就绪', tone: 'success' as const }]
            : []
    if (!isMiddleware && runtime === 'running') {
      const entries = ['服务初始化', '配置已加载', '运行状态已更新', '已就绪']
      logEntries[id] = Array.from({ length: 14 }, (_, n) => ({
        time: new Date(Date.parse(hostSampleTime(host)) - n * 8000).toISOString(),
        level: 'INFO',
        message: n > 9 ? '服务启动中' : entries[n % entries.length]!,
      }))
    }
    return {
      id,
      title,
      hostId: `host-0${host}`,
      hostname: id,
      networks: attachments,
      runtime,
      manageable: !isMiddleware && id !== 'configuration',
      deleteSupported: !isMiddleware && id !== 'configuration',
      info:
        isMiddleware || runtime === 'not-installed'
          ? []
          : [
              { label: '服务 ID', value: id },
              { label: '软件版本', value: '0.1.0' },
              { label: '接口版本', value: '1' },
            ],
      health:
        isMiddleware || runtime === 'not-installed'
          ? null
          : { summary: '就绪', sampledAt: hostSampleTime(host), checks },
    }
  }),
  endpoints: [
    {
      id: 'field',
      title: '现场设备 / 仿真器',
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
    edge('collector-nats', 'collector', 'nats', 'M455 220H486', 470, 188),
    edge('nats-sink', 'nats', 'sink', 'M632 220H663', 648, 188),
    edge('sink-kafka', 'sink', 'kafka', 'M705 189V106H736', 705, 93, 'not-checked'),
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

export const overviewHandlers = [
  http.get(base, () => HttpResponse.json(snapshot)),
  http.get(`${base}/logs/:id`, ({ params }) =>
    HttpResponse.json((logEntries[String(params.id)] ?? []).slice(0, LOG_TAIL)),
  ),
  http.post(`${base}/operation`, async ({ request }) => {
    const input = (await request.json().catch(() => null)) as {
      id?: unknown
      action?: unknown
    } | null
    const { id, action } = input ?? {}
    if (
      typeof id !== 'string' ||
      (action !== 'install' && action !== 'start' && action !== 'stop' && action !== 'delete')
    )
      return HttpResponse.json({ error: { message: '无效的模块操作。' } }, { status: 409 })
    const unit = snapshot.units.find((item) => item.id === id)
    if (!unit || !canOperateUnit(unit, action))
      return HttpResponse.json({ error: { message: '当前状态不允许此操作。' } }, { status: 409 })
    if (snapshot.hosts.find(({ id }) => id === unit.hostId)?.managementReachability !== 'reachable')
      return HttpResponse.json(
        { error: { message: '未确认宿主机可达，暂不可操作。' } },
        { status: 409 },
      )
    unit.runtime = action === 'delete' ? 'not-installed' : action === 'stop' ? 'stopped' : 'running'
    if (action === 'delete') unit.info = []
    if (action === 'install') {
      unit.info = [
        { label: '服务 ID', value: id },
        { label: '软件版本', value: '0.1.0' },
        { label: '接口版本', value: '1' },
      ]
    }
    const time = new Date().toISOString()
    unit.health =
      unit.runtime !== 'running'
        ? null
        : { summary: '就绪', sampledAt: time, checks: unit.health?.checks ?? [] }
    logEntries[id] = [
      {
        time,
        level: 'INFO',
        message: {
          install: '已部署并启动',
          start: '已启动',
          stop: '已停止',
          delete: '模拟删除实例（保留数据）',
        }[action],
      },
      ...(logEntries[id] ?? []),
    ].slice(0, 100)
    // Previous observations are no longer valid after either peer changes state.
    for (const edge of snapshot.edges) {
      if (edge.kind !== 'config' && (edge.from === id || edge.to === id)) edge.state = 'not-checked'
    }
    return HttpResponse.json(snapshot)
  }),
]
