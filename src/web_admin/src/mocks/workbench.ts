import { http, HttpResponse } from 'msw'
import { findMockUnit, mockLifecycle, mockUnitState } from './overview'
import { analysisDevices, analysisPoints } from '../domain/workbench'
import type {
  AdminOperation,
  AdminSnapshot,
  EnergyOperation,
  EnergyState,
  ModuleSummary,
  SampleFilter,
  SampleResult,
  StorageStats,
} from '../domain/workbench'

const CURRENT_HASH = 'a83f0b2c'
const DESIRED_HASH = 'b947d1ef'
const now = () => new Date().toISOString()
const modules: ModuleSummary[] = [
  {
    id: 'configuration',
    name: 'Configuration',
    role: '集中配置',
    state: 'running',
    configHash: DESIRED_HASH,
    manageable: false,
  },
  {
    id: 'collector',
    name: 'Collector',
    role: '数据接入与发布',
    state: 'running',
    configHash: CURRENT_HASH,
    manageable: true,
  },
  {
    id: 'sink',
    name: 'Sink',
    role: '分发与下游投递',
    state: 'running',
    configHash: CURRENT_HASH,
    manageable: true,
  },
  {
    id: 'storage',
    name: 'Storage',
    role: '落库与历史查询',
    state: 'degraded',
    configHash: DESIRED_HASH,
    manageable: true,
  },
  {
    id: 'commander',
    name: 'Commander',
    role: '控制命令执行',
    state: 'running',
    configHash: DESIRED_HASH,
    manageable: true,
  },
  {
    id: 'gateway-g1',
    name: 'Industrial Gateway · G1',
    role: '上行对接 DCEMS',
    state: 'running',
    configHash: DESIRED_HASH,
    manageable: true,
  },
  {
    id: 'gateway-g2',
    name: 'Industrial Gateway · G2',
    role: '下行对接设备',
    state: 'running',
    configHash: DESIRED_HASH,
    manageable: true,
  },
  {
    id: 'energy-manager',
    name: 'EnergyManager',
    role: '风场控制与分配',
    state: 'running',
    configHash: DESIRED_HASH,
    manageable: true,
  },
  {
    id: 'data-generator',
    name: 'Data Generator',
    role: '仿真数据源',
    state: 'stopped',
    configHash: null,
    manageable: true,
  },
]
const admin: AdminSnapshot = {
  modules,
  desiredConfigHash: DESIRED_HASH,
  deployment: { phase: 'plan', checks: [] },
  history: [],
}
let eventSequence = 0
function log(label: string) {
  admin.history.unshift({ id: String(++eventSequence), label, time: now() })
  admin.history = admin.history.slice(0, 20)
}

function fail(message: string, status = 400) {
  return HttpResponse.json({ error: { message } }, { status })
}

function adminSnapshot(): AdminSnapshot {
  return {
    ...admin,
    modules: admin.modules.map((entry) => {
      const unit = findMockUnit(entry.id)
      if (!unit) return entry
      const state = mockUnitState(unit)
      return {
        ...entry,
        hostId: unit.hostId,
        state,
        configHash: state === 'running' ? entry.configHash : null,
      }
    }),
  }
}

function operate(operation: AdminOperation) {
  if ('id' in operation) {
    const module = admin.modules.find((item) => item.id === operation.id)
    const unit = findMockUnit(operation.id)
    if (!module?.manageable || !unit?.manageable) return fail('该服务不能由业务模块列表操作。')
    if (operation.action === 'reload') {
      if (mockUnitState(unit) !== 'running') return fail('主机可达且模块运行中才能重载配置。', 409)
      module.configHash = DESIRED_HASH
    } else {
      const failure = mockLifecycle(operation.id, operation.action)
      if (failure) return fail(failure, 409)
      if (operation.action === 'start') module.configHash = DESIRED_HASH
    }
    log(`${{ start: '启动', stop: '停止', reload: '重载配置' }[operation.action]} · ${module.name}`)
  } else if (operation.action === 'plan') {
    admin.deployment = { phase: 'plan', checks: [] }
    log('生成部署计划')
  } else if (operation.action === 'validate') {
    admin.deployment = {
      phase: 'validated',
      checks: [
        { id: 'compose', label: 'Compose 配置', status: 'ready', detail: '部署定义通过校验' },
        {
          id: 'configuration',
          label: 'Configuration',
          status: 'ready',
          detail: '独立配置服务已就绪',
        },
        { id: 'owner', label: '单实例检查', status: 'ready', detail: '未发现冲突的业务实例' },
      ],
    }
    log('部署预检通过')
  } else if (operation.action === 'deploy') {
    if (admin.deployment.phase !== 'validated') return fail('请先通过部署预检。', 409)
    admin.deployment.phase = 'applied'
    log('应用示例部署 · 现有模块状态核验通过')
  }
  return HttpResponse.json(adminSnapshot())
}

const makeHistory = (targetKw: number, initialKw: number, end: number) =>
  Array.from({ length: 20 }, (_, index) => ({
    time: new Date(end + index * 1000).toISOString(),
    targetKw,
    measuredKw: Math.round(targetKw + (initialKw - targetKw) * Math.exp(-index / 5)),
  }))
const baseTime = Date.now() - 20_000
const energy: EnergyState = {
  enabled: false,
  targetKw: 5200,
  measuredKw: 4860,
  frequencyHz: 49.98,
  updatedAt: null,
  progress: null,
  history: makeHistory(5200, 4860, baseTime),
  devices: analysisDevices.map((id, index) => ({
    id,
    quality: 'GOOD',
    allocatedKw: [1800, 1760, 1640][index]!,
    measuredKw: [1670, 1650, 1540][index]!,
  })),
}
function control(operation: EnergyOperation) {
  if (operation.action === 'set-enabled') {
    energy.enabled = operation.enabled
  } else if (operation.action === 'set-target') {
    if (!energy.enabled) return fail('风场控制未启用，目标未提交。', 409)
    if (
      operation.mode !== 'AGC' ||
      !Number.isFinite(operation.targetKw) ||
      operation.targetKw < 0 ||
      operation.targetKw > 9000
    )
      return fail('目标值须在 0–9000 kW。')
    energy.targetKw = operation.targetKw
    energy.history = makeHistory(energy.targetKw, energy.measuredKw, Date.now() - 19_000)
    energy.measuredKw = energy.history[energy.history.length - 1]!.measuredKw
    energy.devices = energy.devices.map((device, index) => ({
      ...device,
      allocatedKw: Math.round(energy.targetKw * [0.35, 0.34, 0.31][index]!),
      measuredKw: Math.round(energy.measuredKw * [0.35, 0.34, 0.31][index]!),
    }))
    energy.progress = 'APPLIED'
  }
  energy.updatedAt = now()
  return HttpResponse.json(energy)
}

const storage: StorageStats = {
  persistedRows: 152460,
  bufferRows: 320,
  writeUnknown: 0,
  partitions: [
    {
      topic: 'wind.telemetry.business',
      partition: 0,
      lag: 32,
      lastConfirmedOffset: 68124,
      blockReason: '',
    },
    {
      topic: 'wind.telemetry.protocol',
      partition: 0,
      lag: 21,
      lastConfirmedOffset: 52001,
      blockReason: '',
    },
    {
      topic: 'wind.telemetry.raw',
      partition: 0,
      lag: 267,
      lastConfirmedOffset: 32008,
      blockReason: '示例：点表版本尚未登记',
    },
  ],
}

function samples(filter: SampleFilter) {
  const start = Date.parse(filter.startTime)
  const end = Date.parse(filter.endTime)
  const deviceIndex = analysisDevices.findIndex((id) => id === filter.deviceId)
  const point = analysisPoints.find(({ id }) => id === filter.pointId)
  if (!Number.isFinite(start) || !Number.isFinite(end) || start >= end || end - start > 86_400_000)
    return fail('请选择不超过 24 小时且结束晚于开始的时间段。')
  if (deviceIndex < 0 || !point || !['raw', 'protocol', 'business'].includes(filter.level))
    return fail('设备、测点或数据等级无效。')
  const intervalSeconds = Math.max(1, Math.ceil((end - start) / 60_000))
  const rows: SampleResult['rows'] = []
  for (let time = Math.ceil(start / 1000) * 1000; time < end; time += intervalSeconds * 1000) {
    const wave = Math.sin(time / 33_000 + deviceIndex)
    const value =
      point.id === 'active_power'
        ? 1720 + wave * 85 + 45 * deviceIndex
        : point.id === 'reactive_power'
          ? 60 + wave * 16
          : 50 + wave * 0.08
    const quality = (time / 1000) % 23 === 0 ? 'UNCERTAIN' : 'GOOD'
    rows.push({
      time: new Date(time).toISOString(),
      quality,
      value:
        filter.level === 'raw'
          ? Math.round(value * 100)
              .toString(16)
              .toUpperCase()
              .padStart(8, '0')
          : Number(value.toFixed(2)),
    })
  }
  return HttpResponse.json({
    filter,
    rows,
    unit: filter.level === 'raw' ? 'HEX' : point.unit,
    intervalSeconds,
  } satisfies SampleResult)
}

const api = '*/api/v1/ui-preview'
export const workbenchHandlers = [
  http.get(`${api}/admin`, () => HttpResponse.json(adminSnapshot())),
  http.post(`${api}/admin`, async ({ request }) =>
    operate((await request.json()) as AdminOperation),
  ),
  http.get(`${api}/storage`, () => HttpResponse.json(storage)),
  http.get(`${api}/energy`, () => HttpResponse.json(energy)),
  http.post(`${api}/energy`, async ({ request }) =>
    control((await request.json()) as EnergyOperation),
  ),
  http.post(`${api}/samples`, async ({ request }) =>
    samples((await request.json()) as SampleFilter),
  ),
]
