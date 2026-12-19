import { resource } from './resource'
import type { Table } from '../native-config/catalog'
export type RuntimeTable = Table | 'task_evaluation'
export type Action = 'start' | 'stop'
export type TaskState = {
  id: string
  service_id: string
  runtime_instance_id: string | null
  enabled: boolean
  ready: boolean | null
  running: boolean | null
  desired: string | null
  actual: string | null
  reason: string | null
  observed_at: string | null
  actions: Action[]
}
export type Receipt = {
  operation_id: string
  state: string
  items: Array<TaskState & { target_id: string; state: string }>
}
export type Check = {
  confirmation_id: string
  expires_at: string
  farm_id: string
  targets: TaskState[]
  version: string
  count: number
}
export function runtimePath(farm: string, table: RuntimeTable, hash: string) {
  return `admin/runtime/tasks?${new URLSearchParams({ farm, table, hash })}` as const
}
export async function taskRuntime(
  farm: string,
  table: RuntimeTable,
  hash: string,
  signal: AbortSignal,
) {
  return (await resource<{ items: TaskState[] }>(runtimePath(farm, table, hash), undefined, signal))
    .items
}
