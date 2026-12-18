import { resource } from './resource'
import type { Table } from '../native-config/catalog'
export type TaskState = {
  id: string
  service: string
  ready: boolean
  running: boolean
  reason: string
}
export function taskRuntime(
  farm: string,
  table: Table,
  hash: string,
  command?: { id: string; action: 'start' | 'stop' },
  signal?: AbortSignal,
) {
  return resource<TaskState[]>(
    'admin/runtime/tasks?' + new URLSearchParams({ farm, table, hash }),
    command,
    signal,
  )
}
