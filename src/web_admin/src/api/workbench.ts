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

async function preview<T>(path: string, body?: unknown): Promise<T> {
  if (!WORKBENCH_MOCK) throw new ApiError('当前 Web API 未接入此功能。', 501)
  const response = await fetch(
    PREVIEW_BASE + path,
    body === undefined
      ? undefined
      : {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        },
  )
  if (!response.ok) {
    const details = await response.json().catch(() => ({}))
    throw new ApiError(details.error?.message ?? '请求失败。', response.status)
  }
  return response.json() as Promise<T>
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
  snapshot: () => preview<Overview>('/overview'),
  logs: (id: string) => preview<Log[]>(`/overview/logs/${encodeURIComponent(id)}`),
  operate: (id: string, action: Lifecycle) =>
    preview<Overview>('/overview/operation', { id, action }),
}
