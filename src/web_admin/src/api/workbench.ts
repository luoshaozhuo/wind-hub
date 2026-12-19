import { readAll } from './pages'
import { resource } from './resource'
import { ApiError, API_BASE } from './client'
import type { Log, Overview } from '../domain/overview'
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
import type { AdminOperation, AdminSnapshot, EnergyState, StorageStats } from '../domain/workbench'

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
  config_hash: string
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
async function energySnapshot(farm: string, signal?: AbortSignal) {
  const data = await resource<EnergySnapshot>(
    'energy?' + new URLSearchParams({ farm_id: farm }),
    undefined,
    signal,
  )
  if (
    !farm ||
    data.farm !== farm ||
    !data.config_hash ||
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
  admin: (farm: string) => resource<AdminSnapshot>('admin/runtime/admin?farm_id=' + encodeURIComponent(farm)),
  adminOperation: (farm: string, operation: AdminOperation, current: AdminSnapshot) =>
    resource<AdminSnapshot>('admin/runtime/admin?farm_id=' + encodeURIComponent(farm), {
      ...operation, config_hash: current.desiredConfigHash, plan_digest: current.plan_digest,
    }),
  storage: () => operationRequest<StorageStats>('/storage'),
  energy: energySnapshot,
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
    const search = new URLSearchParams({ ...filters, farm_id: farm })
    return readAll<Log & { host: string; module: string }>(
      'logs?' + search,
      signal ?? new AbortController().signal,
    )
  },
}

async function diagnose<T>(farm_id: string, kind: string, target: unknown, signal: AbortSignal) {
  const entry = await resource<{ diagnostic_id: string }>(
    'diagnostics',
    { farm_id, kind, target },
    signal,
  )
  if (!entry.diagnostic_id) throw Error('缺少诊断记录编号。')
  const response = await resource<{
    farm_id: string
    kind: string
    diagnostic_id: string
    observed_at: string
    result: T
  }>(
    'diagnostics/' +
      encodeURIComponent(entry.diagnostic_id) +
      '?farm_id=' +
      encodeURIComponent(farm_id),
    undefined,
    signal,
  )
  if (
    response.farm_id !== farm_id ||
    response.kind !== kind ||
    response.diagnostic_id !== entry.diagnostic_id ||
    !Number.isFinite(Date.parse(response.observed_at))
  )
    throw Error('诊断范围或时间不一致。')
  return response.result
}
export const siteDiagnosticsApi = {
  catalog: (siteId: string, signal?: AbortSignal) =>
    resource<DiagnosticCatalog>(
      'diagnostics/catalog?farm_id=' + encodeURIComponent(siteId),
      undefined,
      signal,
    ),
  probeNetwork: (siteId: string, network: string, signal: AbortSignal) =>
    diagnose<SubnetProbeResult>(siteId, 'host', { network }, signal),
  probePorts: (siteId: string, target: HostProbeTarget, signal: AbortSignal) =>
    diagnose<HostProbeResult>(siteId, 'port', target, signal),
  read: (siteId: string, deviceId: string, tableId: string, signal: AbortSignal) =>
    diagnose<PointObservation[]>(siteId, 'protocol', { deviceId, tableId }, signal),
  async prepareWrite(
    farm_id: string,
    device_id: string,
    operation_id: string,
    config_hash: string,
    value: number | boolean,
  ) {
    const payload = {
      farm_id,
      device_id,
      operation_id,
      config_hash,
      value,
      expires_at: new Date(Date.now() + 60000).toISOString(),
    }
    const check = await resource<{
      confirmation_id: string
      farm_id: string
      version: string
      expires_at: string
      targets: { device_id: string; operation_id: string }[]
    }>('confirmations', { action: 'commands', farm_id, base_digest: config_hash, payload })
    if (
      !check.confirmation_id ||
      check.farm_id !== farm_id ||
      check.version !== config_hash ||
      check.targets?.length !== 1 ||
      check.targets[0].device_id !== device_id ||
      check.targets[0].operation_id !== operation_id
    )
      throw Error('写入对象与核对单不匹配。')
    return async (signal: AbortSignal) => {
      if (!(Date.parse(check.expires_at) > Date.now())) throw Error('核对单已过期。')
      const result = await resource<
        WriteObservation & { device_id: string; farm_id: string; operation_id: string }
      >('commands', { ...payload, confirmation_id: check.confirmation_id }, signal)
      if (
        result.farm_id !== farm_id ||
        result.device_id !== device_id ||
        result.operation_id !== operation_id ||
        !['confirmed_success', 'confirmed_failure', 'unknown'].includes(result.outcome)
      )
        throw Error('写入回执未确认，请查询现场状态，勿重复提交。')
      return result
    }
  },
}
