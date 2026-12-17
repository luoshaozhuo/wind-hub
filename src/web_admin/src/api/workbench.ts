// UI read models. The frozen RPCs are not part of the restored HTTP contract.
// Only the preview adapter uses these routes; real mode never calls them.
import type { HistoryExport, HistoryFilter, HistoryPreview } from '../domain/historyData'
import type { TimeRange } from '../domain/sampleRange'
import { ApiError } from './client'
import type { Lifecycle, Log, Overview } from '../domain/overview'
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

export const WORKBENCH_MOCK = import.meta.env.VITE_API_MODE === 'mock'
const PREVIEW_BASE = '/api/v1/ui-preview'

async function preview<T>(
  path: string,
  body?: unknown,
  options?: { signal?: AbortSignal; timeoutMs: number },
): Promise<T> {
  if (!WORKBENCH_MOCK) throw new ApiError('当前 Web API 未接入此功能。', 501)
  const controller = options ? new AbortController() : undefined
  const cancel = () => controller?.abort()
  options?.signal?.addEventListener('abort', cancel, { once: true })
  if (options?.signal?.aborted) cancel()
  const timer = options ? setTimeout(cancel, options.timeoutMs) : undefined
  try {
    const response = await fetch(PREVIEW_BASE + path, {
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
    throw new ApiError(controller?.signal.aborted ? '请求超时或已中断。' : '无法连接预览服务。', 0)
  } finally {
    if (timer !== undefined) clearTimeout(timer)
    options?.signal?.removeEventListener('abort', cancel)
  }
}

export const workbenchApi = {
  admin: () => preview<AdminSnapshot>('/admin'),
  adminOperation: (operation: AdminOperation) => preview<AdminSnapshot>('/admin', operation),
  storage: () => preview<StorageStats>('/storage'),
  samples: (filter: SampleFilter) => preview<SampleResult>('/samples', filter),
  queryHistory: (filter: HistoryFilter) => preview<HistoryPreview>('/history/query', filter),
  exportHistory: (filter: HistoryFilter, range?: TimeRange) =>
    preview<HistoryExport>('/history/export', { filter, range }),
  energy: (farm: string) => preview<EnergyState>('/energy' + farmQuery(farm)),
  energyOperation: (farm: string, operation: EnergyOperation) =>
    preview<EnergyState>('/energy' + farmQuery(farm), operation),
}

const farmQuery = (farm: string) => (farm ? '?farm=' + encodeURIComponent(farm) : '')

export const overviewApi = {
  snapshot: (signal?: AbortSignal, farm = '') =>
    preview<Overview>('/overview' + farmQuery(farm), undefined, { signal, timeoutMs: 6000 }),
  logs: (id: string, signal?: AbortSignal) =>
    preview<Log[]>(`/overview/logs/${encodeURIComponent(id)}`, undefined, {
      signal,
      timeoutMs: 5000,
    }),
  instanceLogs: (id: string, signal?: AbortSignal, farm = '') =>
    preview<Log[]>(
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
    return preview<(Log & { host: string; module: string })[]>(
      '/overview/historical-logs?' + search,
      undefined,
      { signal, timeoutMs: 5000 },
    )
  },
  addInstance: (hostname: string, address: string, role: string, farm = '') =>
    preview<Overview>(
      '/overview/instance-add',
      { hostname, address, role, farm },
      { timeoutMs: 8000 },
    ),
  operateInstance: (id: string, address: string, action: Lifecycle, farm = '') =>
    preview<Overview>(
      '/overview/instance-operation',
      { id, address, action, farm },
      { timeoutMs: 8000 },
    ),
  operate: (id: string, action: Lifecycle) =>
    preview<Overview>('/overview/operation', { id, action }, { timeoutMs: 8000 }),
}

export const siteDiagnosticsApi = {
  catalog: (siteId: string, signal?: AbortSignal) =>
    preview<DiagnosticCatalog>(diagnosticPath(siteId, 'catalog'), undefined, {
      signal,
      timeoutMs: 6000,
    }),
  probeNetwork: (siteId: string, network: string, signal: AbortSignal) =>
    preview<SubnetProbeResult>(
      diagnosticPath(siteId, 'subnet-probe'),
      { network },
      { signal, timeoutMs: 8000 },
    ),
  probePorts: (siteId: string, target: HostProbeTarget, signal: AbortSignal) =>
    preview<HostProbeResult>(diagnosticPath(siteId, 'port-probe'), target, {
      signal,
      timeoutMs: 8000,
    }),
  read: (siteId: string, deviceId: string, tableId: string, signal: AbortSignal) =>
    preview<PointObservation[]>(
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
    preview<WriteObservation>(
      diagnosticPath(siteId, 'write'),
      { deviceId, tableId, pointId, value },
      { signal, timeoutMs: 8000 },
    ),
}

function diagnosticPath(siteId: string, action: string) {
  return '/diagnostics/' + encodeURIComponent(siteId) + '/' + action
}
