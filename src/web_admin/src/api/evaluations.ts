export const verdicts = {
  PASS: '合格',
  FAIL: '不合格',
  EXEMPT: '免考核',
  INCOMPLETE: '数据不足',
  REVIEW_PENDING: '待复核',
  NOT_APPLICABLE: '不适用',
}
export type Verdict = keyof typeof verdicts
export type Window = { start: string; end: string }
export type Metric = {
  name: string
  value: number | null
  unit: string
  quality: string
  reason?: string
  observed_at: string
  threshold?: number
  verdict: Verdict
}
export type Summary = {
  key: { farm_id: string; result_id: string }
  event_id: string
  target_id: string
  window: Window
  rule_id: string
  basis_version: string
  original_verdict: Verdict
  effective_verdict: Verdict
  batch_id: string
  trial_id?: string
  round_index?: number
  metrics: Metric[]
  event_type: string
  target_scope: string
  reason: string
  ongoing: boolean
}
export type Decision = {
  opinion: string
  evidence_refs: string[]
  verdict: Verdict
  previous_review_id?: string
  expected_selected_result_id?: string
}
export type Review = {
  review_id: string
  decision: Decision
  actor_id: string
  recorded_at: string
  effective_verdict: Verdict
}
export type Detail = {
  summary: Summary
  conditions: Metric[]
  reviews: Review[]
  evidence_refs: string[]
  gaps: Window[]
  replay_available: boolean
  config_hash: string
  algorithm_version: string
  clause_id: string
  cycle_ids: string[]
  command_ids: string[]
  request_ids: string[]
  timing_evidence: Metric[]
  can_review: boolean
  estimated_amount_decimal?: string
  currency?: string
}
export type Bucket = {
  group_key: string
  window: Window
  numerator: number
  denominator: number
  unit: string
  incomplete: number
  exempt: number
  metrics: Metric[]
}
export function verdict(value: Verdict) {
  return Object.prototype.hasOwnProperty.call(verdicts, value) ? verdicts[value] : '不可判'
}
export function percentiles(rows: Summary[]) {
  const groups = new Map<string, number[]>()
  for (const row of rows)
    for (const metric of row.metrics) {
      const key = [
        row.target_scope,
        row.target_id,
        row.rule_id,
        row.basis_version,
        metric.name,
        metric.unit,
      ].join(' · ')
      const values = groups.get(key) ?? []
      if (metric.quality === 'GOOD' && metric.value !== null && Number.isFinite(metric.value))
        values.push(metric.value)
      groups.set(key, values)
    }
  return Array.from(groups, ([name, values]) => {
    values.sort((a, b) => a - b)
    const p = (rank: number) => {
      if (!values.length) return '—'
      const i = (values.length - 1) * rank
      return Number(
        (
          values[Math.floor(i)] +
          (values[Math.ceil(i)] - values[Math.floor(i)]) * (i - Math.floor(i))
        ).toFixed(4),
      )
    }
    return { name, count: values.length, p50: p(0.5), p90: p(0.9), p95: p(0.95), p99: p(0.99) }
  })
}

export type ReplayStatus = {
  key: { farm_id: string; batch_id: string }
  state: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'PARTIAL' | 'FAILED'
  gaps: Window[]
  reason: string
}
export function replayInput(d: Detail) {
  const { key, target_id, target_scope, window, rule_id, basis_version } = d.summary
  return {
    farm_id: key.farm_id,
    scope: { farm_id: key.farm_id, target_ids: [target_id], target_scope, window },
    rule_id,
    basis_version,
    evidence_refs: d.evidence_refs,
    replay_mode: 'original',
  }
}
