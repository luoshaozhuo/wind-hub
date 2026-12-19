import { nativeDraft } from '../native-config/store'
import { once, authorize, sessionHeaders, failure } from './authorization'
import { issueCheck, consumeCheck } from './confirmation'
import { http, HttpResponse } from 'msw'
import {
  normalizeProbeIp,
  subnetOf,
  type HostProbeResult,
  type PointObservation,
  type PortObservation,
} from '../domain/siteDiagnostics'
import { modelOf, pointsOfTable, unitsSeed, type MockDevice, type MockPointDef } from './data'
import { deviceConnected } from './scenarios'
import { configuredMockFarm, farmDeviceEntries, findFarmDevice } from './farmDevices'
import { engineeringValue, protocolReadPoint, writeDevicePoint } from './service'
import { mockState } from './state'
import { pointBoolAt, pointValueAt } from './values'

const root = '*/api/v1/'
const version = () => nativeDraft.value?.hash ?? 'demo'
const session = () => sessionHeaders()['X-CSRF-Token']
const records = new Map<
  string,
  {
    expires: number
    session: string
    data: {
      farm_id: string
      kind: string
      diagnostic_id: string
      observed_at: string
      result: unknown
    }
  }
>()
function operationKey(device: string, point: string) {
  return 'verify.' + JSON.stringify([device, point])
}

const configuredNetworks = [
  '192.168.10.0/24',
  '192.168.60.0/24',
  '192.168.100.0/24',
  '192.168.130.0/24',
  '192.168.151.0/24',
]
const services = {
  application: [
    [22, 'SSH'],
    [80, 'HTTP'],
    [443, 'HTTPS'],
    [1883, 'MQTT'],
    [6379, 'Redis'],
    [9092, 'Kafka'],
  ],
  industrial: [
    [502, 'Modbus/TCP'],
    [2404, 'IEC 104'],
    [4840, 'OPC UA（TCP）'],
    [44818, 'EtherNet/IP'],
    [48898, 'ADS（TCP）'],
  ],
} as const
const protocolPort: Record<string, number> = { modbus: 502, iec104: 2404, ads: 48898 }

function fail(message: string, status = 400) {
  return HttpResponse.json({ error: { message } }, { status })
}
function writable(point: MockPointDef) {
  return (
    point.point_groups.includes('control') &&
    point.address.type === 'holding' &&
    Boolean(point.scale) &&
    ['float32', 'int32', 'int16', 'uint16', 'bool'].includes(point.data_type)
  )
}
function inventory(siteId: string) {
  const hosts = [
    { ip: '192.168.10.20', hostname: 'host-01', up: true, ports: [22, 443, 6379, 9092] },
    { ip: '192.168.10.21', hostname: 'host-02', up: false, ports: [] },
    { ip: '192.168.10.29', hostname: null, up: true, ports: [80, 1883] },
  ]
  return [
    ...(siteId === mockState.settings.site_id ? hosts : []),
    ...farmDeviceEntries(siteId).map(({ device: d }) => ({
      ip: d.host,
      hostname: null,
      up: deviceConnected(d.device_id, d.enabled),
      ports: [d.port ?? protocolPort[modelOf(d)?.protocol ?? '']],
    })),
  ]
}
function scalar(value: number | boolean, type: string) {
  const data = new DataView(new ArrayBuffer(type === 'bool' ? 1 : type.endsWith('16') ? 2 : 4))
  let decoded: number | boolean
  if (type === 'bool') {
    data.setUint8(0, value ? 1 : 0)
    decoded = data.getUint8(0) === 1
  } else if (type === 'int16') {
    data.setInt16(0, Math.round(Number(value)))
    decoded = data.getInt16(0)
  } else if (type === 'uint16') {
    data.setUint16(0, Math.round(Number(value)))
    decoded = data.getUint16(0)
  } else if (type === 'int32') {
    data.setInt32(0, Math.round(Number(value)))
    decoded = data.getInt32(0)
  } else {
    data.setFloat32(0, Number(value))
    decoded = data.getFloat32(0)
  }
  return {
    bytes: Array.from(new Uint8Array(data.buffer), (byte) =>
      byte.toString(16).padStart(2, '0').toUpperCase(),
    ).join(' '),
    decoded,
  }
}
function observation(device: MockDevice, point: MockPointDef, index: number): PointObservation {
  const deviceId = device.device_id
  const response = protocolReadPoint(deviceId, point.point_id, device)
  const common = {
    point: point.point_id,
    dataType: point.data_type,
    unit: unitsSeed[point.unit]?.symbol ?? point.unit,
  }
  if ('error' in response)
    return { ...common, error: response.error.message, raw: null, decoded: null, business: null }
  const sec = Date.parse(response.timestamp) / 1000
  const sample =
    point.data_type === 'bool'
      ? pointBoolAt(deviceId, point.point_id, index, sec)
      : pointValueAt(deviceId, point.point_id, index, sec)
  const { bytes, decoded } = scalar(sample, point.data_type)
  return { ...common, raw: bytes, decoded, business: engineeringValue(point, decoded) }
}

function catalog(siteId: string) {
  const devices = farmDeviceEntries(siteId)
  const networks = devices
    .map(({ device }) => subnetOf(device.host + '/24')?.network)
    .filter((network): network is string => Boolean(network))
  return {
    config_hash: version(),
    operations: Object.fromEntries(
      devices
        .filter((x) => x.device.enabled)
        .map(({ id, device }) => [
          id,
          Object.fromEntries(
            pointsOfTable(modelOf(device)?.point_table ?? '')
              .filter(writable)
              .map((p) => [p.point_id, operationKey(id, p.point_id)]),
          ),
        ]),
    ),
    networks: [
      ...new Set([
        ...(siteId === mockState.settings.site_id ? configuredNetworks : []),
        ...networks,
      ]),
    ],
    devices: devices.map(({ id, device }) => ({
      ...device,
      device_id: id,
      port: device.port ?? undefined,
    })),
    instances: devices.map(({ id, device }) => ({ id, address: device.host })),
    writable: Object.fromEntries(
      devices
        .filter(({ device }) => device.enabled)
        .map(({ id, device }) => [
          id,
          pointsOfTable(modelOf(device)?.point_table ?? '')
            .filter(writable)
            .map((p) => p.point_id),
        ]),
    ),
  }
}
function diagnose(
  siteId: string,
  kind: string,
  body: { network?: string; deviceId: string; tableId: string; kind?: string; instanceId?: string },
) {
  if (kind === 'host') {
    const subnet = typeof body?.network === 'string' ? subnetOf(body.network) : null
    if (!subnet || !catalog(siteId).networks.includes(subnet.network))
      return fail('请输入有效的 IPv4 网段。')
    const entries = inventory(siteId).filter((entry) => subnet.contains(entry.ip))
    const unique = new Map(
      entries
        .filter((entry) => entry.up)
        .map((entry) => [entry.ip, { ip: entry.ip, hostname: entry.hostname }]),
    )
    return HttpResponse.json({
      network: subnet.network,
      hasSamples: entries.length > 0,
      hosts: [...unique.values()].sort((a, b) =>
        a.ip.localeCompare(b.ip, undefined, { numeric: true }),
      ),
    })
  }
  if (kind === 'port') {
    const target = body
    const instanceId =
      target?.kind === 'instance' && typeof target.instanceId === 'string'
        ? target.instanceId
        : null
    const instance = instanceId ? findFarmDevice(siteId, instanceId) : undefined
    if (!instance) return fail('请使用已登记设备。', 404)
    const ip = normalizeProbeIp(instance.host)
    if (!ip) return fail('设备地址无效。')
    const entry = inventory(siteId).find((host) => normalizeProbeIp(host.ip) === ip)
    const descriptions = new Map<number, string>([
      ...services.application.map(([port, name]) => [port, '常用应用 · ' + name] as const),
      ...services.industrial.map(([port, name]) => [port, '工业协议 · ' + name] as const),
    ])
    const candidates = new Set([...descriptions.keys(), ...(entry?.ports ?? [])])
    const ports: PortObservation[] = [...candidates]
      .filter((port) => Number.isInteger(port) && port >= 1 && port <= 65535)
      .sort((a, b) => a - b)
      .map((port) => ({
        port,
        description: descriptions.get(port) ?? '自定义端口',
        state: !entry?.up ? 'not-checked' : entry.ports.includes(port) ? 'open' : 'closed',
      }))
    const result: HostProbeResult = {
      ip,
      hostname: entry?.hostname ?? null,
      instanceId,
      state: !entry ? 'not-checked' : entry.up ? 'responded' : 'no-response',
      ports,
    }
    return HttpResponse.json(result)
  }
  if (kind !== 'protocol') return fail('诊断类型无效。')
  const device = findFarmDevice(siteId, body.deviceId)
  if (!device?.enabled || modelOf(device)?.point_table !== body.tableId)
    return fail('设备与点表不匹配。')
  return HttpResponse.json(pointsOfTable(body.tableId).map((p, i) => observation(device, p, i)))
}
type Intent = {
  farm_id: string
  device_id: string
  operation_id: string
  config_hash: string
  value: number | boolean
  expires_at: string
  confirmation_id: string
}
async function command(request: Request, preview: boolean) {
  const req = (await request.clone().json()) as Intent & {
    payload: Intent
    action: string
    base_digest: string
  }
  const input = preview ? req?.payload : req
  if (!input?.operation_id?.startsWith?.('verify.')) return
  return once(request, async () => {
    const { farm_id: siteId, device_id, operation_id, config_hash, value, expires_at } = input
    if (
      !configuredMockFarm(siteId) ||
      version() !== config_hash ||
      !(Date.parse(expires_at) > Date.now() && Date.parse(expires_at) <= Date.now() + 60000) ||
      (preview &&
        (req.action !== 'commands' || req.farm_id !== siteId || req.base_digest !== config_hash))
    )
      return failure('操作已过期或版本已变化。', 409, 'CONFLICT')
    const pointId = Object.entries(catalog(siteId).operations[device_id] ?? {}).find(
      ([, key]) => key === operation_id,
    )?.[0]
    const device = findFarmDevice(siteId, device_id)
    if (!pointId || !device) return failure('缺少操作权限。', 403)
    const body = {
      deviceId: device_id,
      pointId,
      tableId: modelOf(device)?.point_table ?? '',
      value,
    }
    const d = findFarmDevice(siteId, body.deviceId)
    if (!d?.enabled || modelOf(d)?.point_table !== body.tableId) return fail('设备与点表不匹配。')
    const points = pointsOfTable(body.tableId)
    const i = points.findIndex((p) => p.point_id === body.pointId)
    const p = points[i]
    if (!p || !writable(p)) return fail('该测点未配置为可写。')
    if (
      p.data_type === 'bool'
        ? typeof body.value !== 'boolean'
        : typeof body.value !== 'number' || !Number.isFinite(body.value)
    )
      return fail('值与点的数据类型不匹配。')
    const raw = typeof body.value === 'boolean' ? body.value : (body.value - p.offset) / p.scale
    const range =
      p.data_type === 'uint16'
        ? [0, 65535]
        : p.data_type === 'int16'
          ? [-32768, 32767]
          : p.data_type === 'int32'
            ? [-2147483648, 2147483647]
            : [-3.402823466e38, 3.402823466e38]
    if (typeof raw === 'number' && (raw < range[0] || raw > range[1]))
      return fail('输入超出测点编码范围。')
    const encoded = scalar(raw, p.data_type)
    const scope = [
      siteId,
      device_id,
      operation_id,
      config_hash,
      value,
      expires_at,
      body.tableId,
      p.scale,
      p.offset,
      p.data_type,
      p.address,
    ]
    if (preview)
      return HttpResponse.json({
        ...issueCheck('commands', scope),
        farm_id: siteId,
        version: config_hash,
        count: 1,
        targets: [{ device_id, operation_id }],
      })
    if (!consumeCheck(input.confirmation_id, 'commands', scope))
      return failure('核对已过期或绑定变化。', 409, 'CONFLICT')
    const result = writeDevicePoint(
      d.device_id,
      body.pointId,
      engineeringValue(p, encoded.decoded),
      d,
    )
    return HttpResponse.json({
      device_id,
      operation_id,
      farm_id: siteId,
      encoded: encoded.bytes,
      outcome: result.outcome,
      message: result.error,
      readback: result.success ? observation(d, p, i) : null,
    })
  })
}
export const siteDiagnosticsHandlers = [
  http.post(root + 'confirmations', ({ request }) => command(request, true)),
  http.post(root + 'commands', ({ request }) => command(request, false)),
  http.get(root + 'diagnostics/catalog', ({ request }) => {
    const denied = authorize(request)
    if (denied) return denied
    const farm = new URL(request.url).searchParams.get('farm_id')
    return configuredMockFarm(farm)
      ? HttpResponse.json(catalog(farm))
      : failure('请选择已配置风场。', 409)
  }),
  http.post(root + 'diagnostics', ({ request }) =>
    once(request, async () => {
      const { farm_id, kind, target } = (await request.json()) as {
        farm_id: string
        kind: string
        target: Parameters<typeof diagnose>[2]
      }
      if (!configuredMockFarm(farm_id) || !target) return failure('诊断目标无效。')
      const response = diagnose(farm_id, kind, target)
      if (!response.ok) return response
      const diagnostic_id = crypto.randomUUID()
      for (const [id, entry] of records)
        if (entry.expires <= Date.now() || entry.session !== session()) records.delete(id)
      records.set(diagnostic_id, {
        session: session(),
        expires: Date.now() + 60000,
        data: {
          farm_id,
          kind,
          diagnostic_id,
          observed_at: new Date().toISOString(),
          result: await response.json(),
        },
      })
      return HttpResponse.json({ diagnostic_id }, { status: 201 })
    }),
  ),
  http.get(root + 'diagnostics/:id', ({ request, params }) => {
    const denied = authorize(request)
    if (denied) return denied
    const entry = records.get(String(params.id))
    if (
      !entry ||
      entry.session !== session() ||
      entry.data.farm_id !== new URL(request.url).searchParams.get('farm_id')
    )
      return failure('诊断记录不可用。', 404)
    if (entry.expires <= Date.now()) return failure('诊断结果已过期。', 410)
    return HttpResponse.json(entry.data)
  }),
]
