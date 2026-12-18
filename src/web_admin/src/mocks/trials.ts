import { http, HttpResponse } from 'msw'
import { accountRoles } from '../domain/admin'
import type { EnergyState } from '../domain/workbench'
import { validatePlan, type Round, type Trial, type TrialPlan } from '../api/trials'
import { authorize, failure, once, sessionHeaders } from './authorization'
import { paginate } from './pagination'

type Entry = {
  baselines: Record<string, number>[]
  plan: TrialPlan
  status: Trial
  rounds: Round[]
  next: number
}
export const trialHistory = new Map<string, Entry[]>()
const iso = (at: number) => new Date(at).toISOString()
export function trialActive(farm: string) {
  return trialHistory.get(farm)?.find((e) => !['COMPLETED', 'ABORTED'].includes(e.status.phase))
}
function ready(state: EnergyState, ids: string[]) {
  return (
    state.enabled &&
    !state.automatic &&
    ids.every((id) =>
      state.devices.some(
        (u) =>
          u.id === id &&
          u.ready &&
          u.communicating &&
          u.monitor.running &&
          u.quality === 'GOOD' &&
          !u.monitor.localControl &&
          u.nacelleWindSpeed >= 5 &&
          u.nacelleWindSpeed <= 12,
      ),
    )
  )
}
function published(state: EnergyState, hash: string, farm: string): TrialPlan[] {
  return [1, 3, 0].map((n) => {
    const device_ids = state.devices.slice(0, n || 1).map((u) => u.id)
    const reason = trialActive(farm)
      ? '当前风场已有试验'
      : !state.enabled
        ? '请在控制台核对并启用能量管理'
        : state.automatic
          ? '自动控制尚未移交'
          : !ready(state, device_ids)
            ? '设备未就绪或风速超出范围'
            : ''
    return {
      plan_id: n === 0 ? 'P-增益扫描' : n === 1 ? 'P-单机阶跃' : 'P-群控阶跃',
      device_ids,
      channel: 'P',
      algorithm_id: 'demo-proportional-v1',
      repeats: 2,
      max_wait_ms: 10000,
      hold_ms: 25000,
      recovery_ms: 5000,
      total_budget_ms: n === 0 ? 240000 : 160000,
      enabled: true,
      config_hash: hash,
      can_start: !reason,
      reason,
      recovery_policy: '撤销临时覆盖，重新核实控制来源和正常目标',
      cases: (n === 0 ? [100, 100, 100] : [100, -100]).map((step, index) => ({
        step,
        unit: 'kW',
        settings: [{ parameter_id: 'kp', value: n === 0 ? 0.5 + 0.5 * index : 1, unit: '1' }],
        entry_ranges: [{ signal: '风速', lower: 5, upper: 12, unit: 'm/s', window_ms: 3000 }],
      })),
    }
  })
}
function stop(entry: Entry, reason: string, now: number) {
  Object.assign(entry.status, {
    phase: 'STOPPING',
    changed_at: iso(now),
    reason,
    can_abort: false,
    recovery_state: 'PENDING',
  })
  entry.next = now + 1000
}
// 模拟时间按绝对时刻推进，轮次与轮询频率无关，不写现场或普通控制目标。
function advance(e: Entry, state: EnergyState | undefined, hash: string, now: number) {
  const { plan, status, rounds } = e
  const observable =
    !!state &&
    hash === plan.config_hash &&
    plan.device_ids.every((id) =>
      state.devices.some((u) => u.id === id && u.communicating && u.quality === 'GOOD'),
    )
  if (status.phase === 'UNRESOLVED') {
    if (!observable) return
    status.phase = 'STOPPING'
    e.next = now
  }
  if (
    !['STOPPING', 'COMPLETED', 'ABORTED'].includes(status.phase) &&
    (!state || hash !== plan.config_hash || !ready(state, plan.device_ids))
  )
    stop(e, '控制条件或配置发生变化', now)
  while (now >= e.next) {
    const at = e.next
    const last = rounds[rounds.length - 1]
    status.changed_at = iso(at)
    if (status.phase === 'STOPPING') {
      if (!observable) {
        status.phase = 'UNRESOLVED'
        status.recovery_state = 'UNKNOWN'
        e.next = Infinity
        if (last && !last.ended_at) last.status = { ...status }
        return
      }
      status.phase = 'ABORTED'
      status.recovery_state = 'RESTORED'
      if (last && !last.ended_at) {
        last.ended_at = iso(at)
        last.status = { ...status }
      }
      e.next = Infinity
    } else if (status.phase === 'WAITING') {
      status.phase = 'APPLYING'
      status.round_index++
      status.cycle_ids = [status.trial_id + '-' + status.round_index]
      e.baselines.push(
        Object.fromEntries(
          plan.device_ids.map((id) => [id, state!.devices.find((u) => u.id === id)!.measuredKw]),
        ),
      )
      rounds.push({
        status: { ...status },
        case_no: Math.floor((status.round_index - 1) / plan.repeats) + 1,
        repeat_no: ((status.round_index - 1) % plan.repeats) + 1,
        device_ids: plan.device_ids,
        cycle_ids: status.cycle_ids,
        started_at: iso(at),
        ended_at: null,
      })
      e.next += plan.hold_ms
    } else if (status.phase === 'APPLYING') {
      status.phase = 'RECOVERING'
      status.recovery_state = 'PENDING'
      last.status = { ...status }
      e.next += plan.recovery_ms
    } else if (status.phase === 'RECOVERING') {
      status.recovery_state = 'RESTORED'
      last.ended_at = iso(at)
      last.status = { ...status, phase: 'COMPLETED', can_abort: false }
      if (rounds.length === plan.cases.length * plan.repeats) {
        status.phase = 'COMPLETED'
        status.can_abort = false
        e.next = Infinity
      } else {
        status.phase = 'WAITING'
        e.next += 3000
      }
    } else break
  }
}
export function trialLocked(farm: string, state: EnergyState, hash: string) {
  const active = trialActive(farm)
  if (!active) return false
  advance(active, state, hash, Date.now())
  return !!trialActive(farm)
}
const root = '*/api/v1/'
export function trialHandlers(
  energy: (farm: string) => Promise<EnergyState | undefined>,
  version: () => string,
) {
  const checks = new Map<string, { signature: string; expires: number }>()
  const operations = new Map<string, { session: string; trial_id: string }>()
  async function snapshot(farm: string) {
    const state = await energy(farm)
    const active = trialActive(farm)
    if (active) advance(active, state, version(), Date.now())
    return state
  }
  async function lookup(request: Request, id?: string, rounds = false) {
    const denied = authorize(request, accountRoles)
    if (denied) return denied
    const q = new URL(request.url).searchParams
    const farm = q.get('farm_id')
    if (!farm || Number(q.get('page_size') ?? 100) > 200) return failure('风场或分页无效。')
    const state = await snapshot(farm)
    const rows = trialHistory.get(farm) ?? []
    if (new URL(request.url).pathname.endsWith('/project/resources/serv_energy_trial')) {
      const plans = state ? published(state, version(), farm) : []
      if (authorize(request))
        for (const p of plans) {
          p.can_start = false
          p.reason = '无试验启动权限'
        }
      return paginate(request, plans)
    }
    if (!id)
      return paginate(
        request,
        rows.map((e) => ({ ...e.status, can_abort: e.status.can_abort && !authorize(request) })),
      )
    const hit = rows.find((e) => e.status.trial_id === id)
    if (!hit) return failure('未找到试验。', 404)
    return rounds
      ? paginate(request, hit.rounds)
      : HttpResponse.json({ ...hit.status, can_abort: hit.status.can_abort && !authorize(request) })
  }
  async function perform(request: Request, preview: boolean, abort?: string) {
    const body = (await request.json()) as Record<string, unknown>
    const input = (preview ? body?.payload : body) as {
      farm_id: string
      config_hash: string
      plan_id: string
      confirmed_device_ids: string[]
      expires_at: string
      confirmation_id: string
      reason: string
    }
    if (!input || typeof input.farm_id !== 'string' || !input.farm_id.trim())
      return failure('缺少试验范围。')
    const farm = input.farm_id
    const state = abort ? undefined : await snapshot(farm)
    const denied = authorize(request)
    if (denied) return denied
    const session = sessionHeaders()['X-CSRF-Token']
    const operation_id = request.headers.get('Idempotency-Key')!
    const now = Date.now()
    let trial_id = abort
    if (abort) {
      if (
        typeof input.reason !== 'string' ||
        !input.reason.trim() ||
        Object.keys(input).some((k) => !['reason', 'farm_id'].includes(k))
      )
        return failure('请填写中止原因。')
      const entry = trialActive(farm)
      if (!entry || entry.status.trial_id !== abort || !entry.status.can_abort)
        return failure('试验已退出或正在中止。', 409)
      stop(entry, input.reason, now)
    } else {
      if (
        Object.keys(input).some(
          (k) =>
            ![
              'farm_id',
              'plan_id',
              'config_hash',
              'confirmed_device_ids',
              'expires_at',
              ...(preview ? [] : ['confirmation_id']),
            ].includes(k),
        )
      )
        return failure('未知试验字段。')
      const plan =
        state && published(state, version(), farm).find((p) => p.plan_id === input.plan_id)
      if (
        !plan ||
        input.config_hash !== plan.config_hash ||
        !Array.isArray(input.confirmed_device_ids) ||
        JSON.stringify([...input.confirmed_device_ids].sort()) !==
          JSON.stringify([...plan.device_ids].sort())
      )
        return failure('生效方案或设备范围已变化。', 409)
      const reason = validatePlan(plan)
      if (reason) return failure(reason, 412)
      const expires = Date.parse(input.expires_at)
      if (!(expires > now && expires <= now + 60000)) return failure('启动期限无效。', 409)
      const signature = JSON.stringify([session, farm, plan, expires])
      if (preview) {
        if (body.farm_id !== farm || body.base_digest !== plan.config_hash)
          return failure('工作范围错误。')
        for (const [key, c] of checks) if (c.expires <= now) checks.delete(key)
        const confirmation_id = crypto.randomUUID()
        checks.set(confirmation_id, { signature, expires })
        return HttpResponse.json({
          confirmation_id,
          expires_at: input.expires_at,
          version: plan.config_hash,
          farm_id: farm,
          targets: plan.device_ids,
          count: plan.device_ids.length,
          diff: plan.cases,
        })
      }
      if (checks.get(input.confirmation_id)?.signature !== signature)
        return failure('核对单已失效。', 409)
      checks.delete(input.confirmation_id)
      trial_id = crypto.randomUUID()
      const status: Trial = {
        trial_id,
        start_request_id: operation_id,
        plan_id: plan.plan_id,
        config_hash: plan.config_hash,
        phase: 'WAITING',
        round_index: 0,
        changed_at: iso(now),
        cycle_ids: [],
        reason: '',
        recovery_state: 'NONE',
        can_abort: true,
      }
      trialHistory.set(farm, [
        { status, plan, rounds: [], baselines: [], next: now + 3000 },
        ...(trialHistory.get(farm) ?? []),
      ])
    }
    operations.set(operation_id, { session, trial_id: trial_id! })
    return HttpResponse.json(
      {
        operation_id,
        state: 'ACCEPTED',
        items: [{ trial_id, target_id: trial_id, state: 'ACCEPTED', observed_at: iso(now) }],
      },
      { status: 202, headers: { Location: '/api/v1/operations/' + operation_id } },
    )
  }
  return [
    http.get(root + 'project/resources/serv_energy_trial', ({ request }) => lookup(request)),
    http.get(root + 'trials', ({ request }) => lookup(request)),
    http.get(root + 'trials/:id', ({ request, params }) => lookup(request, String(params.id))),
    http.get(root + 'trials/:id/rounds', ({ request, params }) =>
      lookup(request, String(params.id), true),
    ),
    http.post(root + 'confirmations', async ({ request }) => {
      if (((await request.clone().json()) as { action?: string })?.action !== 'trials') return
      return once(request, () => perform(request, true))
    }),
    http.post(root + 'trials', ({ request }) => once(request, () => perform(request, false))),
    http.post(root + 'trials/:id/abort', ({ request, params }) =>
      once(request, () => perform(request, false, String(params.id))),
    ),
    http.get(root + 'operations/:id', ({ request, params }) => {
      const entry = operations.get(String(params.id))
      if (!entry) return
      if (entry.session !== sessionHeaders()['X-CSRF-Token']) return failure('无权核对。', 403)
      return (
        authorize(request) ??
        HttpResponse.json({
          operation_id: params.id,
          state: 'SUCCEEDED',
          items: [{ target_id: entry.trial_id, trial_id: entry.trial_id, state: 'SUCCEEDED' }],
        })
      )
    }),
  ]
}
