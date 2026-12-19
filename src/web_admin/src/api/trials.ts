import { readAll } from './pages'

export type TrialCase = {
  step: number
  unit: string
  settings: { parameter_id: string; value: number; unit: string }[]
  entry_ranges: { signal: string; lower: number; upper: number; window_ms: number; unit: string }[]
}
export type TrialPlan = {
  plan_id: string
  device_ids: string[]
  channel: 'P' | 'Q'
  algorithm_id: string
  repeats: number
  max_wait_ms: number
  hold_ms: number
  recovery_ms: number
  total_budget_ms: number
  cases: TrialCase[]
  enabled: boolean
  config_hash: string
  can_start: boolean
  reason: string
  recovery_policy: string
}
export type Trial = {
  trial_id: string
  start_request_id: string
  phase: string
  round_index: number
  plan_id: string
  config_hash: string
  cycle_ids: string[]
  reason: string
  changed_at: string
  recovery_state: string
  can_abort: boolean
}
export type Round = {
  status: Trial
  case_no: number
  repeat_no: number
  device_ids: string[]
  cycle_ids: string[]
  started_at: string
  ended_at: string | null
}
export const phaseNames: Record<string, string> = {
  WAITING: '等待准入',
  APPLYING: '施加阶跃',
  RECOVERING: '恢复中',
  COMPLETED: '已完成',
  STOPPING: '正在中止',
  ABORTED: '已中止',
  UNRESOLVED: '退出待核实',
}
export function trialBudget(plan: TrialPlan) {
  return (plan.max_wait_ms + plan.hold_ms + plan.recovery_ms) * plan.cases.length * plan.repeats
}
export function validatePlan(plan: TrialPlan) {
  if (!plan.enabled || !plan.config_hash || !plan.plan_id || !plan.algorithm_id)
    return '方案未启用或未生效'
  if (
    !plan.device_ids.length ||
    new Set(plan.device_ids).size !== plan.device_ids.length ||
    plan.device_ids.some((id) => !id.trim())
  )
    return '设备范围无效'
  if (
    ![plan.repeats, plan.max_wait_ms, plan.hold_ms, plan.recovery_ms, plan.total_budget_ms].every(
      (v) => Number.isSafeInteger(v) && v > 0,
    )
  )
    return '次数和时间须为正整数'
  if (
    !plan.cases.length ||
    plan.cases.some(
      (c) =>
        !Number.isFinite(c.step) ||
        !c.step ||
        c.unit !== (plan.channel === 'P' ? 'kW' : 'kvar') ||
        !c.entry_ranges.length ||
        c.entry_ranges.some(
          (r) =>
            !r.signal ||
            !Number.isFinite(r.lower) ||
            !Number.isFinite(r.upper) ||
            r.lower > r.upper ||
            !Number.isSafeInteger(r.window_ms) ||
            r.window_ms <= 0,
        ) ||
        new Set(c.settings.map((s) => s.parameter_id)).size !== c.settings.length ||
        c.settings.some((s) => !s.parameter_id || !Number.isFinite(s.value)),
    )
  )
    return '工况、阶跃或参数无效'
  if (trialBudget(plan) > plan.total_budget_ms) return '全部轮次超出累计预算'
  return plan.can_start ? '' : plan.reason || '当前不允许启动'
}
export function trialList<T>(
  path: import('./resource').ResourcePath,
  farm_id: string,
  signal: AbortSignal,
) {
  return readAll<T>(`${path}?${new URLSearchParams({ farm_id })}`, signal, 100)
}
