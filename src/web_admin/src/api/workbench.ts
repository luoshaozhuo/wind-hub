// UI read models. The frozen RPCs are not part of the restored HTTP contract.
// Only the preview adapter uses these routes; real mode never calls them.
import { ApiError } from './client'
import type { Lifecycle, Log, Overview } from '../domain/overview'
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
  energy: () => preview<EnergyState>('/energy'),
  energyOperation: (operation: EnergyOperation) => preview<EnergyState>('/energy', operation),
}

export const overviewApi = {
  snapshot: (signal?: AbortSignal) =>
    preview<Overview>('/overview', undefined, { signal, timeoutMs: 6000 }),
  logs: (id: string, signal?: AbortSignal) =>
    preview<Log[]>(`/overview/logs/${encodeURIComponent(id)}`, undefined, {
      signal,
      timeoutMs: 5000,
    }),
  operate: (id: string, action: Lifecycle) =>
    preview<Overview>('/overview/operation', { id, action }, { timeoutMs: 8000 }),
}
