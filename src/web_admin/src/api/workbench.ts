import { resource } from './resource'
import type { HistoryExport, HistoryFilter, HistoryPreview } from '../domain/historyData'
import type { TimeRange } from '../domain/sampleRange'
import { ApiError, API_BASE } from './client'
import type { Lifecycle, Log, Overview } from '../domain/overview'
import type { EnergyFrame } from '../domain/energyTelemetry'
import type { energyResponse } from '../domain/energyResponse'
// UI read models. The frozen RPCs are not part of the restored HTTP contract.
import type {
  DiagnosticCatalog,
  HostProbeResult,
  HostProbeTarget,
  SubnetProbeResult,
  PointObservation,
  WriteObservation,
} from '../domain/siteDiagnostics'
import type {
  AdminOperation,
  AdminSnapshot,
  EnergyOperation,
  EnergyState,
  SampleFilter,
  SampleResult,
  StorageStats,
} from '../domain/workbench'

const ADMIN_BASE = API_BASE + '/api/v1/admin/runtime'
async function operationRequest<T>(
  path: string,
  body?: unknown,
  options?: { signal?: AbortSignal; timeoutMs: number },
): Promise<T> {
  const controller = options ? new AbortController() : undefined
  const cancel = () => controller?.abort()
  options?.signal?.addEventListener('abort', cancel, { once: true })
  if (options?.signal?.aborted) cancel()
  const timer = options ? setTimeout(cancel, options.timeoutMs) : undefined
  try {
    const response = await fetch(ADMIN_BASE + path, {
      signal: controller?.signal,
      ...(body === undefined
        ? {}
        : {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
          }),
    })
    if (!response.ok) {
      const details = await response.json().catch(() => ({}))
      throw new ApiError(details.error?.message ?? '请求失败。', response.status)
    }
    return (await response.json()) as T
  } catch (error) {
    if (!options || error instanceof ApiError) throw error
    throw new ApiError(controller?.signal.aborted ? '请求超时或已中断。' : '无法连接运维服务。', 0)
  } finally {
    if (timer !== undefined) clearTimeout(timer)
    options?.signal?.removeEventListener('abort', cancel)
  }
}

type ResponseStats = ReturnType<typeof energyResponse>
export type EnergySnapshot = Omit<EnergyState, 'telemetry'> & {
  farm: string
  source: string
  writable: boolean
  frames: EnergyFrame[]
  response?: ResponseStats
  unitResponses: Record<
    string,
    { feedback: NonNullable<EnergyState['feedback']>; response: ResponseStats }
  >
}
async function energySnapshot(farm: string, operation?: EnergyOperation, signal?: AbortSignal) {
  const data = await resource<EnergySnapshot>('energy/console' + farmQuery(farm), operation, signal)
  if (
    !farm ||
    data.farm !== farm ||
    !data.source ||
    !Array.isArray(data.frames) ||
    !data.frames.length ||
    !Array.isArray(data.devices) ||
    !data.unitResponses ||
    data.frames.some(
      (frame, i) =>
        !Number.isFinite(frame.at) ||
        !Array.isArray(frame.farm) ||
        !frame.units ||
        (i > 0 && frame.at <= data.frames[i - 1].at),
    )
  )
    throw new ApiError('风场或能量管理采样数据无效。', 502)
  return data
}
export const workbenchApi = {
  admin: () => operationRequest<AdminSnapshot>('/admin'),
  adminOperation: (operation: AdminOperation) =>
    operationRequest<AdminSnapshot>('/admin', operation),
  storage: () => operationRequest<StorageStats>('/storage'),
  samples: (filter: SampleFilter) => operationRequest<SampleResult>('/samples', filter),
  queryHistory: (filter: HistoryFilter) =>
    resource<HistoryPreview>('exploration/history/query', filter),
  exportHistory: (filter: HistoryFilter, range?: TimeRange) =>
    resource<HistoryExport>('exploration/history/export', { filter, range }),
  energy: (farm: string, signal?: AbortSignal) => energySnapshot(farm, undefined, signal),
  energyOperation: (farm: string, operation: EnergyOperation) => energySnapshot(farm, operation),
}

const farmQuery = (farm: string) => (farm ? '?farm=' + encodeURIComponent(farm) : '')

export const overviewApi = {
  snapshot: (signal?: AbortSignal, farm = '') =>
    operationRequest<Overview>('/overview' + farmQuery(farm), undefined, {
      signal,
      timeoutMs: 6000,
    }),
  logs: (id: string, signal?: AbortSignal) =>
    operationRequest<Log[]>(`/overview/logs/${encodeURIComponent(id)}`, undefined, {
      signal,
      timeoutMs: 5000,
    }),
  instanceLogs: (id: string, signal?: AbortSignal, farm = '') =>
    operationRequest<Log[]>(
      `/overview/instance-logs/${encodeURIComponent(id)}` + farmQuery(farm),
      undefined,
      {
        signal,
        timeoutMs: 5000,
      },
    ),
  historicalLogs: (
    filters: {
      host: string
      unit: string
      start?: string
      end?: string
      level: string
      keyword: string
    },
    signal?: AbortSignal,
    farm = '',
  ) => {
    const search = new URLSearchParams({ ...filters, farm })
    return operationRequest<(Log & { host: string; module: string })[]>(
      '/overview/historical-logs?' + search,
      undefined,
      { signal, timeoutMs: 5000 },
    )
  },
  addInstance: (hostname: string, address: string, role: string, farm = '', instance?: string) =>
    operationRequest<Overview>(
      '/overview/instance-add',
      { hostname, address, role, farm, instance },
      { timeoutMs: 8000 },
    ),
  operateInstance: (id: string, address: string, action: Lifecycle, farm = '') =>
    operationRequest<Overview>(
      '/overview/instance-operation',
      { id, address, action, farm },
      { timeoutMs: 8000 },
    ),
  operate: (id: string, action: Lifecycle) =>
    operationRequest<Overview>('/overview/operation', { id, action }, { timeoutMs: 8000 }),
}

export const siteDiagnosticsApi = {
  catalog: (siteId: string, signal?: AbortSignal) =>
    operationRequest<DiagnosticCatalog>(diagnosticPath(siteId, 'catalog'), undefined, {
      signal,
      timeoutMs: 6000,
    }),
  probeNetwork: (siteId: string, network: string, signal: AbortSignal) =>
    operationRequest<SubnetProbeResult>(
      diagnosticPath(siteId, 'subnet-probe'),
      { network },
      { signal, timeoutMs: 8000 },
    ),
  probePorts: (siteId: string, target: HostProbeTarget, signal: AbortSignal) =>
    operationRequest<HostProbeResult>(diagnosticPath(siteId, 'port-probe'), target, {
      signal,
      timeoutMs: 8000,
    }),
  read: (siteId: string, deviceId: string, tableId: string, signal: AbortSignal) =>
    operationRequest<PointObservation[]>(
      diagnosticPath(siteId, 'read'),
      { deviceId, tableId },
      { signal, timeoutMs: 8000 },
    ),
  write: (
    siteId: string,
    deviceId: string,
    tableId: string,
    pointId: string,
    value: number | boolean,
    signal: AbortSignal,
  ) =>
    operationRequest<WriteObservation>(
      diagnosticPath(siteId, 'write'),
      { deviceId, tableId, pointId, value },
      { signal, timeoutMs: 8000 },
    ),
}

function diagnosticPath(siteId: string, action: string) {
  return '/diagnostics/' + encodeURIComponent(siteId) + '/' + action
}
