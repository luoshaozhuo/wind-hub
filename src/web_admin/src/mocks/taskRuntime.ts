import { http, HttpResponse } from 'msw'
import { definitions, roleOf } from '../domain/composeDeployment'
import { taskBindings } from '../native-config/database'
import { taskTable } from '../native-config/catalog'
import type { DeploymentSnapshot } from '../api/deployment'
import type { TaskState } from '../api/taskRuntime'

const path = '*/api/v1/admin/runtime/tasks'
const active = new Map<string, string>()
export function clearTasks(farm: string, unit: string) {
  for (const [key, owner] of active) if (owner === JSON.stringify([farm, unit])) active.delete(key)
}
export function taskHandlers(snapshot: (farm: string) => DeploymentSnapshot) {
  async function handle({ request }: { request: Request }) {
    const q = new URL(request.url).searchParams
    const farm = q.get('farm') ?? ''
    const table = Object.values(taskTable).find((t) => t === q.get('table'))
    const fail = (message: string) => HttpResponse.json({ error: { message } }, { status: 409 })
    if (!table || !farm) return fail('任务范围无效')
    const command =
      request.method === 'POST'
        ? ((await request.json()) as { id: string; action: string })
        : undefined
    if (request.method === 'POST' && (!command || !['start', 'stop'].includes(command.action)))
      return fail('任务操作无效')
    const { currentFile } = await import('./adminResources')
    const file = await currentFile()
    if ('rows' in file || file.hash !== q.get('hash')) return fail('工作库已变化，请刷新')
    const bindings = await taskBindings(file, table, farm)
    if ((await currentFile()).hash !== file.hash) return fail('工作库已变化，请刷新')
    const view = snapshot(farm)
    const defs = definitions(view.compose)
    const states = bindings.map((row) => {
      const id = String(row.id),
        service = String(row.service_id)
      const units = view.units.filter((u) => {
        const def = defs[u.hostname]
        if (!def) return false
        const role = roleOf(u.hostname, def)
        const env = def.environment as Record<string, string> | string[] | undefined
        const configured = Array.isArray(env)
          ? env.find((v) => typeof v === 'string' && v.startsWith('SERVICE_ID='))?.slice(11)
          : env?.SERVICE_ID
        const kind = table === 'task_delivery' ? 'sink' : table.slice(5).replace('_', '-')
        return (
          (role === kind || role.startsWith(kind + '-')) &&
          (configured
            ? configured === service
            : role === row.hostname || u.hostname === row.hostname || role === service)
        )
      })
      const unit = units.length === 1 ? units[0] : undefined
      const owner = JSON.stringify([farm, unit?.id])
      const key = JSON.stringify([farm, table, id, service])
      const reason = !row.farm_enabled
        ? '风场未启用'
        : !row.service_enabled
          ? '服务未启用'
          : !unit
            ? '服务未就绪'
            : view.checks[unit.hostId]?.status !== 'ready'
              ? '主机未就绪'
              : unit.runtime !== 'running'
                ? '服务未运行'
                : unit.health?.summary !== 'READY' ||
                    unit.health.checks.some((c) => c.tone === 'warning')
                  ? '服务未就绪'
                  : !row.effective_enabled
                    ? '任务未启用'
                    : ''
      const running = active.get(key) === owner
      return {
        key,
        owner,
        state: { id, service, ready: !reason, running, reason } satisfies TaskState,
      }
    })
    if (command) {
      const item = states.find((t) => t.state.id === command.id)
      if (!item || !item.state.ready) return fail(item?.state.reason || '未找到任务')
      const start = command.action === 'start'
      if (start === item.state.running) return fail('任务状态已变化，请刷新')
      if (start) active.set(item.key, item.owner)
      else active.delete(item.key)
      item.state.running = start
    }
    return HttpResponse.json(states.map((i) => i.state))
  }
  return [http.get(path, handle), http.post(path, handle)]
}
