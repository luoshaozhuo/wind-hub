import { observationHandler } from './observations'
import { evaluationHandlers } from './evaluations'
import { historyHandler } from './controlHistory'
import { trialHandlers, trialLocked } from './trials'
import { eventHandlers, projectEvent } from './events'
import { authorize, failure } from './authorization'
import { accountRoles } from '../domain/admin'
import { nativeDraft } from '../native-config/store'
import { getConfigCounts } from '../native-config/database'
import { monitorSnapshot, monitorDetail } from './monitoring'
import { commandHandlers, mockOperations } from './commands'
import { mockHistoryExport, mockHistoryPreview, type HistoryFilter } from '../domain/historyData'
import type { TimeRange } from '../domain/sampleRange'
import { delay, http, HttpResponse } from 'msw'
import type { ConfigurationSnapshot, ConfigUpdateResult } from '../domain/projectConfig'
import { mockDatabaseBase64, mockDatabaseSha } from './configBackupFixture'
import { applyDataPathChanges } from '../domain/dataPath'
import { mockDataPathRecords } from './dataPath'
import { mockState } from './state'
import { findMockUnit, mockLifecycle, mockUnitState } from './overview'
import { applyEnergyOperation, makeEnergyState, settleEnergyRestarts } from './energyConsole'
import { analysisDevices, analysisPoints } from '../domain/workbench'
import { inventoryForSite, summarizeInventory } from './dataInventory'
import { liveWaveTimes, syntheticWave } from './realtimeWaveform'
import type { WavePoint } from '../domain/waveRecording'
import { mockSeries } from './exploration'
import type { Selection } from '../domain/exploration'
import { graph, isEditable, type Groups } from '../domain/energyParameterFlow'
import { energyWindow } from '../domain/energyTelemetry'
import { latestUnitFeedback, energyResponse } from '../domain/energyResponse'
import type { EnergySnapshot } from '../api/workbench'
import { readCompose } from './registry'
import { plannedDataLinks } from '../domain/dataLineage'
import { previewDevices } from './farmCatalog'
import { useConfigStore } from '../stores/config'
import type {
  AdminOperation,
  AdminSnapshot,
  EnergyOperation,
  ModuleSummary,
  SampleFilter,
  SampleResult,
  StorageStats,
} from '../domain/workbench'

const CURRENT_HASH = 'a83f0b2c'
const DESIRED_HASH = mockDatabaseSha
let dataPathRecords = mockDataPathRecords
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
      module.configHash = admin.desiredConfigHash
    } else {
      const failure = mockLifecycle(operation.id, operation.action)
      if (failure) return fail(failure, 409)
      if (operation.action === 'start') module.configHash = admin.desiredConfigHash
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

const configuredEnergy = makeEnergyState()
let farmSample:
  | {
      hash: string
      farm: string
      available: Promise<boolean>
      state: ReturnType<typeof makeEnergyState>
    }
  | undefined
async function sampleFarm(id: unknown) {
  const file = nativeDraft.value
  if (!file) return eligibleProject(id)
  if (typeof id !== 'string' || !file.farms.some((farm) => farm.id === id)) return false
  if (farmSample?.hash !== file.hash || farmSample.farm !== id) {
    farmSample = {
      hash: file.hash,
      farm: id,
      state: makeEnergyState(),
      available: getConfigCounts(file, ['inst_device'], id).then(
        (counts) => counts.inst_device > 0,
      ),
    }
  }
  return (
    (await farmSample.available) && nativeDraft.value?.hash === file.hash && farmSample.farm === id
  )
}
const energyFarm = mockState.settings.site_id
const eligibleEnergy = (request: Request) =>
  energyForFarm(new URL(request.url).searchParams.get('farm') ?? '')
async function energyForFarm(farm: string) {
  if (!(await sampleFarm(farm))) return undefined
  if (nativeDraft.value) return farmSample?.farm === farm ? farmSample.state : undefined
  return farm === energyFarm && eligibleProject(farm) ? configuredEnergy : undefined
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

const api = '*/api/v1/admin/runtime'
const project = '*/api/v1/project-config/:siteId'
const backupBytes = () => Uint8Array.from(atob(mockDatabaseBase64), (char) => char.charCodeAt(0))

function configService() {
  return findMockUnit('configuration')
}
function configurationStatus(): ConfigurationSnapshot {
  const service = configService()
  // RPC accessibility is independent from reachability of the Docker management plane.
  const connected = service?.runtime === 'running'
  return {
    connected,
    softwareVersion: connected
      ? (service?.info.find((row) => row.label === '软件版本')?.value ?? null)
      : null,
    databaseVersion: connected ? 1 : null,
    configHash: connected ? admin.desiredConfigHash : null,
    modules: admin.modules
      .filter((module) => module.id !== 'configuration')
      .map((module) => {
        const unit = findMockUnit(module.id)
        const state = unit ? mockUnitState(unit) : 'unknown'
        return {
          id: module.id,
          name: module.name,
          host: unit?.hostId ?? '—',
          state,
          configHash: state === 'running' ? module.configHash : null,
          lastKnownHash: state === 'running' ? null : module.configHash,
        }
      }),
  }
}

function eligibleProject(siteId: unknown) {
  return Boolean(mockState.settings.site_id) && siteId === mockState.settings.site_id
}
function guardConfig(siteId: unknown, request: Request) {
  if (!eligibleProject(siteId)) return fail('当前风场已变化，未执行操作。', 409)
  if (request.signal.aborted) return fail('请求已取消。', 409)
  if (configService()?.runtime !== 'running') return fail('配置服务连接异常。', 503)
  if (request.headers.get('If-Match') !== '"' + admin.desiredConfigHash + '"')
    return fail('配置 Hash 已变化，请核对后重试。', 409)
}
function draftKey(request: Request) {
  const query = new URL(request.url).searchParams
  return JSON.stringify([
    'windhub.energy-parameter-flow.v2',
    true,
    query.get('farm'),
    query.get('version') || null,
  ])
}
function consoleSnapshot(
  state: ReturnType<typeof makeEnergyState>,
  request: Request,
): EnergySnapshot {
  const { telemetry, ...rest } = state
  const now = Date.now()
  const end = Math.max(
    Math.floor(now / 1000) * 1000,
    telemetry.changes[telemetry.changes.length - 1]?.frame.at ?? 0,
  )
  const unitResponses: EnergySnapshot['unitResponses'] = {}
  for (const { id } of state.devices) {
    const feedback = latestUnitFeedback(telemetry, id, end)
    if (feedback)
      unitResponses[id] = { feedback, response: energyResponse(telemetry, feedback, end, id) }
  }
  return {
    ...rest,
    source: 'mock',
    farm: new URL(request.url).searchParams.get('farm') ?? '',
    writable: true,
    frames: energyWindow(telemetry, end, 60),
    response: state.feedback ? energyResponse(telemetry, state.feedback, end) : undefined,
    unitResponses,
  }
}
export const workbenchHandlers = [
  http.get('*/api/v1/governance/lineage', ({ request }) => {
    const farm = new URL(request.url).searchParams.get('farm') ?? ''
    const config = useConfigStore()
    const base = config.systemInfo.siteId.trim()
    const seeded = farm === base
    const devices = previewDevices(farm, base, config.devices)
    return HttpResponse.json({
      devices,
      deviceModels: config.deviceModels,
      pointTables: config.pointTables,
      points: config.points,
      units: config.units,
      tasks: seeded ? config.tasks : [],
      sinks: seeded ? config.sinks : [],
      links: plannedDataLinks(readCompose(seeded ? '' : farm), seeded),
    })
  }),

  http.get('*/api/v1/energy/draft', ({ request }) => {
    try {
      const groups = JSON.parse(localStorage.getItem(draftKey(request)) ?? '{}')
      if (!groups || typeof groups !== 'object' || Array.isArray(groups))
        return fail('无法读取草稿。')
      return HttpResponse.json(
        Object.fromEntries(
          Object.entries(groups).filter(
            ([key, group]) =>
              (key.startsWith('global:') ||
                graph.some(([id]) => key.startsWith(id + ':') && isEditable(id))) &&
              group &&
              typeof group === 'object' &&
              'values' in group,
          ),
        ),
      )
    } catch {
      return fail('无法读取本地草稿。')
    }
  }),
  http.post('*/api/v1/energy/draft', async ({ request }) => {
    try {
      const groups = (await request.json()) as Groups
      if (request.signal.aborted) return fail('请求已取消', 409)
      localStorage.setItem(draftKey(request), JSON.stringify(groups))
      return HttpResponse.json(groups)
    } catch {
      return fail('草稿未保存，请检查存储空间。')
    }
  }),
  http.post('*/api/v1/exploration/series', async ({ request }) => {
    const { farm, selection } = (await request.json()) as { farm: string; selection: Selection }
    if (!(await sampleFarm(farm))) return fail('当前风场暂无可分析样本。', 404)
    return HttpResponse.json(mockSeries(selection))
  }),

  http.get('*/api/v1/governance/inventory', async ({ request }) => {
    const farm = new URL(request.url).searchParams.get('farm') ?? ''
    return HttpResponse.json(summarizeInventory(inventoryForSite(farm, await sampleFarm(farm))))
  }),
  http.post('*/api/v1/exploration/live', async ({ request }) => {
    const { farm, minutes, devices, points } = (await request.json()) as {
      farm: string
      minutes: 10 | 30 | 60
      devices: string[]
      points: WavePoint[]
    }
    if (
      ![10, 30, 60].includes(minutes) ||
      !devices?.length ||
      !points?.length ||
      devices.some((id) => !analysisDevices.some((d) => id === d)) ||
      points.some((id) => !analysisPoints.some((p) => id === p.id))
    )
      return fail('请检查采样范围')
    const times = (await sampleFarm(farm)) ? liveWaveTimes(Date.now(), minutes) : []
    return HttpResponse.json({
      source: 'mock',
      frames: times.map((at) => ({
        at,
        values: devices.flatMap((id) => points.map((point) => syntheticWave(at, point, id))),
      })),
    })
  }),

  http.get(project + '/data-path', ({ params }) => {
    if (!eligibleProject(params.siteId)) return fail('请先配置当前风场。', 409)
    if (!configurationStatus().connected) return fail('配置服务连接异常。', 503)
    return HttpResponse.json({ hash: admin.desiredConfigHash, records: dataPathRecords })
  }),
  http.post(project + '/data-path', async ({ params, request }) => {
    const denied = guardConfig(params.siteId, request)
    if (denied) return denied
    try {
      const { changes } = (await request.json()) as {
        changes: Parameters<typeof applyDataPathChanges>[1]
      }
      const draft = applyDataPathChanges(dataPathRecords, changes)
      const digest = await crypto.subtle.digest(
        'SHA-256',
        new TextEncoder().encode(JSON.stringify(draft)),
      )
      const stale = guardConfig(params.siteId, request)
      if (stale) return stale
      dataPathRecords = draft
      admin.desiredConfigHash = Array.from(new Uint8Array(digest), (byte) =>
        byte.toString(16).padStart(2, '0'),
      ).join('')
      return HttpResponse.json({ hash: admin.desiredConfigHash, records: dataPathRecords })
    } catch (error) {
      return fail(error instanceof Error ? error.message : '配置校验失败。')
    }
  }),
  http.get(project + '/status', ({ params }) =>
    eligibleProject(params.siteId)
      ? HttpResponse.json(configurationStatus())
      : fail('请先配置当前风场。', 409),
  ),
  http.get(
    project + '/backup',
    ({ params, request }) =>
      guardConfig(params.siteId, request) ??
      (admin.desiredConfigHash !== DESIRED_HASH
        ? fail('已应用数据通路草稿；本示例不导出修改后的 SQLite。', 409)
        : null) ??
      new HttpResponse(backupBytes().buffer, {
        headers: { 'Content-Type': 'application/x-sqlite3' },
      }),
  ),
  http.post(project + '/restore', async ({ params, request }) => {
    const denied = guardConfig(params.siteId, request)
    if (denied) return denied
    const expected = backupBytes()
    const supplied = new Uint8Array(await request.arrayBuffer())
    await delay(300)
    const stale = guardConfig(params.siteId, request)
    if (stale) return stale
    if (supplied.length !== expected.length || !supplied.every((byte, i) => byte === expected[i]))
      return fail('只接受本 Mock 预览下载的 SQLite 示例备份。未应用文件。')
    // The fixture represents the initial state only; restore never reloads a module.
    dataPathRecords = mockDataPathRecords
    admin.desiredConfigHash = DESIRED_HASH
    log('恢复 Mock 配置库备份')
    return new HttpResponse(null, { status: 204 })
  }),
  http.post(project + '/notify', async ({ params, request }) => {
    await delay(450)
    const denied = guardConfig(params.siteId, request)
    if (denied) return denied
    const results = admin.modules
      .filter((module) => module.id !== 'configuration')
      .map((module): ConfigUpdateResult => {
        const identity = { id: module.id, name: module.name }
        const unit = findMockUnit(module.id)
        const state = unit ? mockUnitState(unit) : 'unknown'
        if (state !== 'running')
          return {
            ...identity,
            result: 'skipped',
            detail:
              state === 'unreachable'
                ? '模块通信异常，未能通知'
                : state === 'not-installed'
                  ? '模块未部署'
                  : state === 'stopped'
                    ? '模块未运行'
                    : '模块状态未确认',
          }
        if (module.configHash === admin.desiredConfigHash)
          return { ...identity, result: 'current', detail: 'Hash 已一致' }
        module.configHash = admin.desiredConfigHash
        return { ...identity, result: 'updated', detail: 'Mock 模块已确认加载' }
      })
    log('通知所有业务模块更新配置')
    return HttpResponse.json(results)
  }),
  http.get(`${api}/admin`, () => HttpResponse.json(adminSnapshot())),
  http.post(`${api}/admin`, async ({ request }) =>
    operate((await request.json()) as AdminOperation),
  ),
  http.get(`${api}/storage`, () => HttpResponse.json(storage)),
  ...eventHandlers(energyForFarm),
  ...evaluationHandlers(
    (farm) =>
      nativeDraft.value
        ? nativeDraft.value.farms.some((f) => f.id === farm)
        : eligibleProject(farm),
    () => nativeDraft.value?.hash ?? 'demo',
  ),
  observationHandler(energyForFarm, () => nativeDraft.value?.hash ?? 'demo'),
  historyHandler(energyForFarm, () => nativeDraft.value?.hash ?? 'demo'),
  ...trialHandlers(energyForFarm, () => nativeDraft.value?.hash ?? 'demo'),
  ...commandHandlers(energyForFarm, () => nativeDraft.value?.hash ?? 'demo'),
  http.get('*/api/v1/monitor', async ({ request }) => {
    const denied = authorize(request, accountRoles)
    if (denied) return denied
    const query = new URL(request.url).searchParams
    const farm = query.get('farm_id') ?? ''
    const minutes =
      (Date.parse(query.get('to') ?? '') - Date.parse(query.get('from') ?? '')) / 60000
    const state = await energyForFarm(farm)
    if (!state) return failure('当前风场暂无设备监控数据。', 404)
    if (minutes !== 10 && minutes !== 30 && minutes !== 60 && minutes !== 1440)
      return failure('时间范围无效。')
    const result = monitorSnapshot(state, farm, minutes, Date.parse(query.get('to')!) - 1000)
    result.devices = result.devices.map((d) => ({
      ...d,
      monitor: { ...d.monitor, alarms: d.monitor.alarms.map((e) => projectEvent(d.id, e)) },
    }))
    return HttpResponse.json({
      ...result,
      observed_at: new Date(result.frame.at).toISOString(),
      config_hash: nativeDraft.value?.hash ?? 'demo',
      writable: !authorize(request),
    })
  }),
  http.get('*/api/v1/devices/:id', async ({ request, params }) => {
    const denied = authorize(request, accountRoles)
    if (denied) return denied
    const q = new URL(request.url).searchParams
    const farm_id = q.get('farm_id') ?? '',
      device_id = String(params.id)
    const end = Date.parse(q.get('to') ?? '')
    if (
      !(end > Date.parse(q.get('from') ?? '')) ||
      q.getAll('device_ids').some((d) => d !== device_id)
    )
      return failure('设备范围或时间无效。')
    const state = await energyForFarm(farm_id)
    const result = state && monitorDetail(state, farm_id, device_id, end - 1000)
    if (!result) return failure('当前风场不存在此设备。', 404)
    const writable = !authorize(request)
    return HttpResponse.json({
      farm_id,
      device_id,
      config_hash: nativeDraft.value?.hash ?? 'demo',
      role_values: result.role_values,
      detail: result.detail,
      writable,
      operations: writable ? mockOperations(result.unit) : {},
    })
  }),
  http.get('*/api/v1/energy/console', async ({ request }) => {
    const energy = await eligibleEnergy(request)
    if (!energy) return fail('当前风场暂无能量管理数据。', 404)
    settleEnergyRestarts(energy)
    return HttpResponse.json(consoleSnapshot(energy, request))
  }),
  http.post('*/api/v1/energy/console', async ({ request }) => {
    const energy = await eligibleEnergy(request)
    if (!energy) return fail('当前风场暂无能量管理数据。', 404)
    const operation = (await request.json()) as EnergyOperation
    if (request.signal.aborted || !(await eligibleEnergy(request)))
      return fail('请求已取消或风场已变化。', 409)
    if (
      trialLocked(
        new URL(request.url).searchParams.get('farm') ?? '',
        energy,
        nativeDraft.value?.hash ?? 'demo',
      ) &&
      !(operation.action === 'set-enabled' && !operation.enabled)
    )
      return failure('主动试验期间禁止普通调节。', 409)
    const error = applyEnergyOperation(energy, operation)
    return error
      ? fail(error.message, error.status)
      : HttpResponse.json(consoleSnapshot(energy, request))
  }),
  http.post(`*/api/v1/exploration/history/query`, async ({ request }) => {
    try {
      const filter = (await request.json()) as HistoryFilter
      return HttpResponse.json(mockHistoryPreview(filter, await sampleFarm(filter?.farm)))
    } catch (error) {
      return fail(error instanceof Error ? error.message : '查询失败。')
    }
  }),
  http.post(`*/api/v1/exploration/history/export`, async ({ request }) => {
    try {
      const { filter, range } = (await request.json()) as {
        filter: HistoryFilter
        range?: TimeRange
      }
      return HttpResponse.json(mockHistoryExport(filter, range, await sampleFarm(filter?.farm)))
    } catch (error) {
      return fail(error instanceof Error ? error.message : '导出失败。')
    }
  }),
  http.post(`${api}/samples`, async ({ request }) =>
    samples((await request.json()) as SampleFilter),
  ),
]
