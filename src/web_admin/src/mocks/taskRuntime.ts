import { http, HttpResponse } from 'msw'
import { definitions, roleOf } from '../domain/composeDeployment'
import { taskBindings } from '../native-config/database'
import { taskTable } from '../native-config/catalog'
import type { DeploymentSnapshot } from '../api/deployment'
import { authorize, failure, once, sessionHeaders } from './authorization'
import type { TaskState, Receipt } from '../api/taskRuntime'

const path = '*/api/v1/admin/runtime/tasks'
export function activeTask(table: string, id: unknown) {
  for (const key of active.keys()) {
    const [, kind, task] = JSON.parse(key)
    if (kind === table && task === id) return true
  }
  return false
}
const active = new Map<string, string>()
export function clearTasks(farm: string, unit: string) {
  for (const [key, owner] of active) if (owner === JSON.stringify([farm, unit])) active.delete(key)
}
export function taskHandlers(snapshot: (farm: string) => DeploymentSnapshot) {
  const checks = new Map<string, { scope: string; expires: number }>()
  const results = new Map<string, { session: string; receipt: Receipt }>()
  async function handle(request: Request, preview = false) {
    const denied = authorize(
      request,
      request.method === 'GET' ? ['管理员', '运维人员', '只读用户'] : undefined,
    )
    if (denied) return denied
    const session = sessionHeaders()['X-CSRF-Token']
    const q = new URL(request.url).searchParams
    const body =
      request.method === 'POST' ? ((await request.json()) as Record<string, unknown>) : undefined
    if (request.method === 'POST' && (!body || typeof body !== 'object'))
      return failure('缺少任务参数。')
    if (
      preview &&
      (body?.action !== 'admin.runtime.tasks' ||
        Object.keys(body).some((k) => !['action', 'farm_id', 'base_digest', 'payload'].includes(k)))
    )
      return failure('核对动作无效。')
    const command = (preview ? body?.payload : body) as
      { id: string; action: 'start' | 'stop'; table?: string; confirmation_id?: string } | undefined
    if (
      body &&
      (!command ||
        typeof command.id !== 'string' ||
        !['start', 'stop'].includes(command.action) ||
        Object.keys(command).some(
          (k) => !['id', 'action', preview ? 'table' : 'confirmation_id'].includes(k),
        ))
    )
      return failure('任务操作无效。')
    const farm = preview ? body?.farm_id : q.get('farm')
    const hash = preview ? body?.base_digest : q.get('hash')
    const table = [...Object.values(taskTable), 'task_evaluation' as const].find(
      (t) => t === (preview ? command?.table : q.get('table')),
    )
    if (!table || !farm || typeof farm !== 'string' || !hash) return failure('任务范围无效。')
    const fail = (message: string) => failure(message, 409, 'CONFLICT')
    const { currentFile } = await import('./adminResources')
    const file = await currentFile()
    if ('rows' in file || file.hash !== hash) return fail('工作库已变化，请刷新')
    const bindings = await taskBindings(file, table, farm)
    if ((await currentFile()).hash !== file.hash) return fail('工作库已变化，请刷新')
    if (session !== sessionHeaders()['X-CSRF-Token']) return failure('会话已切换。', 403)
    const view = snapshot(farm)
    const defs = definitions(view.compose)
    const observed_at = new Date().toISOString()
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
        const kind =
          table === 'task_evaluation'
            ? 'energy-evaluator'
            : table === 'task_delivery'
              ? 'sink'
              : table.slice(5).replace('_', '-')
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
        state: {
          id,
          service_id: service,
          runtime_instance_id: unit?.id ?? null,
          enabled: !!row.enabled,
          ready: !reason,
          running: reason ? null : running,
          reason: reason || null,
          observed_at: reason ? null : observed_at,
          desired: reason ? null : running ? 'RUNNING' : 'STOPPED',
          actual: reason ? null : running ? 'RUNNING' : 'STOPPED',
          actions: reason ? [] : running ? ['stop'] : ['start'],
        } satisfies TaskState,
      }
    })
    if (command) {
      const item = states.find((t) => t.state.id === command.id)
      if (!item || !item.state.ready)
        return failure(item?.state.reason || '未找到任务', 412, 'NOT_READY')
      const start = command.action === 'start'
      if (start === item.state.running) return fail('任务状态已变化，请刷新。')
      const scope = JSON.stringify([session, item.key, item.owner, hash, command.action])
      const now = Date.now()
      if (preview) {
        for (const [id, c] of checks) if (c.expires <= now) checks.delete(id)
        const confirmation_id = crypto.randomUUID()
        const expires = now + 60000
        checks.set(confirmation_id, { scope, expires })
        return HttpResponse.json({
          confirmation_id,
          expires_at: new Date(expires).toISOString(),
          farm_id: farm,
          targets: [item.state],
          version: hash,
          count: 1,
          diff: { running: [!start, start] },
        })
      }
      const check = checks.get(command.confirmation_id ?? '')
      if (!check || check.scope !== scope || check.expires <= now) return fail('核对单已失效。')
      checks.delete(command.confirmation_id!)
      const operation_id = request.headers.get('Idempotency-Key')!
      const target_id = command.id
      const accepted = {
        operation_id,
        state: 'ACCEPTED',
        items: [{ ...item.state, target_id, state: 'ACCEPTED' }],
      }
      if (start) active.set(item.key, item.owner)
      else active.delete(item.key)
      const actual = start ? 'RUNNING' : 'STOPPED'
      const receipt: Receipt = {
        operation_id,
        state: 'SUCCEEDED',
        items: [
          {
            ...item.state,
            target_id,
            state: 'SUCCEEDED',
            running: start,
            desired: actual,
            actual,
            actions: start ? ['stop'] : ['start'],
          },
        ],
      }
      results.set(operation_id, { session, receipt })
      return HttpResponse.json(accepted, {
        status: 202,
        headers: { Location: '/api/v1/operations/' + operation_id },
      })
    }
    return HttpResponse.json({ items: states.map((i) => i.state) })
  }
  return [
    http.get(path, ({ request }) => handle(request)),
    http.post(path, ({ request }) => once(request, () => handle(request))),
    http.post('*/api/v1/confirmations', ({ request }) =>
      once(request, () => handle(request, true)),
    ),
    http.get('*/api/v1/operations/:id', ({ request, params }) => {
      const result = results.get(String(params.id))
      if (!result) return
      return (
        authorize(request) ??
        (result.session === sessionHeaders()['X-CSRF-Token']
          ? HttpResponse.json(result.receipt)
          : failure('操作不可见。', 403))
      )
    }),
  ]
}
