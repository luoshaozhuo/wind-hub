import { delay, http, HttpResponse } from 'msw'
import {
  normalizeProbeIp,
  manualProbeScope,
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

const root = '*/api/v1/admin/runtime/diagnostics/:siteId'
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

export const siteDiagnosticsHandlers = [
  http.get(root + '/catalog', ({ params }) => {
    if (!configuredMockFarm(params.siteId)) return fail('请先选择已配置的电场。', 409)
    const devices = farmDeviceEntries(params.siteId)
    const networks = devices
      .map(({ device }) => subnetOf(device.host + '/24')?.network)
      .filter((network): network is string => Boolean(network))
    return HttpResponse.json({
      networks: [
        ...new Set([
          ...(params.siteId === mockState.settings.site_id ? configuredNetworks : []),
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
    })
  }),
  http.post(root + '/subnet-probe', async ({ params, request }) => {
    const body = (await request.json().catch(() => null)) as { network?: unknown } | null
    await delay(350)
    if (request.signal.aborted) return fail('请求已中止。', 409)
    if (params.siteId !== manualProbeScope && !configuredMockFarm(params.siteId))
      return fail('风场已切换。', 409)
    const subnet = typeof body?.network === 'string' ? subnetOf(body.network) : null
    if (!subnet) return fail('请输入有效的 IPv4 网段。')
    const entries = (params.siteId === manualProbeScope ? [] : inventory(params.siteId)).filter(
      (entry) => subnet.contains(entry.ip),
    )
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
  }),
  http.post(root + '/port-probe', async ({ params, request }) => {
    const target = (await request.json().catch(() => null)) as {
      kind?: unknown
      instanceId?: unknown
      ip?: unknown
    } | null
    await delay(450)
    if (request.signal.aborted) return fail('请求已中止。', 409)
    if (params.siteId !== manualProbeScope && !configuredMockFarm(params.siteId))
      return fail('风场已切换。', 409)

    const instanceId =
      target?.kind === 'instance' && typeof target.instanceId === 'string'
        ? target.instanceId
        : null
    const instance =
      instanceId && params.siteId !== manualProbeScope
        ? findFarmDevice(params.siteId, instanceId)
        : undefined
    if (target?.kind === 'instance' && !instance) return fail('当前风场没有此设备实例。', 404)
    const ip = instance
      ? normalizeProbeIp(instance.host)
      : target?.kind === 'ip' && typeof target.ip === 'string'
        ? normalizeProbeIp(target.ip)
        : null
    if (!ip) return fail('请输入有效的单个 IP，或选择配置了 IP 的设备实例。')
    const entry = (params.siteId === manualProbeScope ? [] : inventory(params.siteId)).find(
      (host) => normalizeProbeIp(host.ip) === ip,
    )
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
  }),
  http.post(root + '/read', async ({ params, request }) => {
    const body = (await request.json()) as { deviceId: string; tableId: string }
    await delay(350)
    if (!configuredMockFarm(params.siteId)) return fail('电场已切换。', 409)
    const device = findFarmDevice(params.siteId, body.deviceId)
    if (!device?.enabled || modelOf(device)?.point_table !== body.tableId)
      return fail('设备与点表不匹配。')
    return HttpResponse.json(pointsOfTable(body.tableId).map((p, i) => observation(device, p, i)))
  }),
  http.post(root + '/write', async ({ params, request }) => {
    const body = (await request.json()) as {
      deviceId: string
      tableId: string
      pointId: string
      value: number | boolean
    }
    await delay(400)
    if (request.signal.aborted) return fail('请求已中止。', 409)
    if (!configuredMockFarm(params.siteId)) return fail('电场已切换。', 409)
    const d = findFarmDevice(params.siteId, body.deviceId)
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
    const result = writeDevicePoint(
      d.device_id,
      body.pointId,
      engineeringValue(p, encoded.decoded),
      d,
    )
    return HttpResponse.json({
      encoded: encoded.bytes,
      outcome: result.outcome,
      message: result.error,
      readback: result.success ? observation(d, p, i) : null,
    })
  }),
]
