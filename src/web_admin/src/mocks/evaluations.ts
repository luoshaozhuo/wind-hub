import { http, HttpResponse } from 'msw'
import type { Bucket, Decision, Detail, Review, Summary, Verdict, Window } from '../api/evaluations'
import { verdicts } from '../api/evaluations'
import { accountRoles } from '../domain/admin'
import { useAccountPreview } from '../stores/accountPreview'
import { authorize, failure, once } from './authorization'
import { paginate } from './pagination'

const root = '*/api/v1/'
function demo(farm_id: string, config_hash: string) {
  const end = Math.floor(Date.now() / 60000) * 60000
  return Array.from({ length: 48 }, (_, i): Detail => {
    const continuous = i % 2 === 1
    const start = end - (i + 1) * 120000
    const window = {
      start: new Date(start).toISOString(),
      end: new Date(start + 60000).toISOString(),
    }
    const value = i % 11 === 0 ? null : continuous ? 5 + (i % 7) : 1 + (i % 9) / 4
    const threshold = continuous ? 8 : 2
    const original_verdict = value === null ? 'INCOMPLETE' : value <= threshold ? 'PASS' : 'FAIL'
    const event_id = farm_id + '-' + start
    const summary: Summary = {
      key: { farm_id, result_id: 'online-' + event_id },
      event_id,
      target_id: farm_id,
      target_scope: 'farm',
      window,
      rule_id: continuous ? 'demo-tracking' : 'demo-response',
      basis_version: 'demo-1',
      batch_id: 'online',
      original_verdict,
      effective_verdict: original_verdict,
      event_type: continuous ? 'continuous' : 'response',
      ongoing: false,
      reason: value === null ? '样本覆盖不足' : value > threshold ? '超过工程阈值' : '满足工程阈值',
      metrics: [
        {
          name: continuous ? '最大偏差' : '响应延迟',
          value,
          threshold,
          unit: continuous ? 'kW' : 's',
          quality: value === null ? 'BAD' : 'GOOD',
          observed_at: window.end,
          verdict: original_verdict,
        },
      ],
    }
    return {
      summary,
      conditions: [],
      reviews: [],
      evidence_refs: ['sample-' + event_id],
      gaps: value === null ? [window] : [],
      replay_available: false,
      config_hash,
      algorithm_version: 'demo-1',
      clause_id: '内部工程基准',
      cycle_ids: [],
      command_ids: [],
      request_ids: [],
      timing_evidence: [],
      can_review: true,
    }
  })
}
export function statistics(rows: Summary[], window: Window): Bucket[] {
  const groups = new Map<string, Bucket>()
  for (const row of rows) {
    const group_key = [row.rule_id, row.basis_version, row.target_scope, row.target_id].join(' · ')
    const bucket = groups.get(group_key) ?? {
      group_key,
      window,
      numerator: 0,
      denominator: 0,
      incomplete: 0,
      exempt: 0,
      unit: '次',
      metrics: [],
    }
    switch (row.effective_verdict) {
      case 'PASS':
        bucket.numerator++
        bucket.denominator++
        break
      case 'FAIL':
        bucket.denominator++
        break
      case 'INCOMPLETE':
        bucket.incomplete++
        break
      case 'EXEMPT':
        bucket.exempt++
        break
    }
    groups.set(group_key, bucket)
  }
  return [...groups.values()]
}
export function evaluationHandlers(configured: (farm: string) => boolean, version: () => string) {
  const ledger = new Map<string, Detail[]>()
  function load(farm: string) {
    if (!configured(farm)) return
    if (!ledger.has(farm)) ledger.set(farm, demo(farm, version()))
    return ledger.get(farm)!
  }
  function list(request: Request, stats = false) {
    const denied = authorize(request, accountRoles)
    if (denied) return denied
    const q = new URL(request.url).searchParams
    const farm = q.get('farm_id') ?? ''
    const from = q.get('from') ?? '',
      to = q.get('to') ?? ''
    if (!(Date.parse(from) < Date.parse(to))) return failure('账期无效。')
    const entries = load(farm)
    if (!entries) return failure('风场不可用。', 404)
    const items = entries
      .map((e) => e.summary)
      .filter(
        (s) =>
          Date.parse(s.window.start) >= Date.parse(from) &&
          Date.parse(s.window.start) < Date.parse(to) &&
          (!q.has('batch_id') || s.batch_id === q.get('batch_id')) &&
          (!q.has('trial_id') || s.trial_id === q.get('trial_id')) &&
          (!q.has('target_ids') || q.getAll('target_ids').includes(s.target_id)) &&
          (!q.has('verdicts') || q.getAll('verdicts').includes(s.effective_verdict)),
      )
    if (stats)
      return HttpResponse.json({
        buckets: statistics(items, { start: from, end: to }),
        snapshot: farm + '-' + entries.reduce((n, e) => n + e.reviews.length, 0),
      })
    return paginate(request, items)
  }
  return [
    http.get(root + 'project/resources/serv_evaluation_rule', ({ request }) => {
      const denied = authorize(request, accountRoles)
      if (denied) return denied
      if (!configured(new URL(request.url).searchParams.get('farm_id') ?? ''))
        return failure('风场不可用。', 404)
      return paginate(
        request,
        ['response', 'tracking'].map((kind, i) => ({
          id: 'demo-' + kind,
          basis_id: '内部工程基准',
          clause_id: i ? '持续跟踪偏差' : '有功响应延迟',
          algorithm_id: kind,
          options: {
            category: 'internal',
            enabled: true,
            version: 'demo-1',
            threshold: i ? 8 : 2,
            unit: i ? 'kW' : 's',
          },
        })),
      )
    }),
    http.get(root + 'evaluations', ({ request }) => list(request)),
    http.get(root + 'statistics', ({ request }) => list(request, true)),
    http.get(root + 'evaluations/:id', ({ request, params }) => {
      const denied = authorize(request, accountRoles)
      if (denied) return denied
      const detail = load(new URL(request.url).searchParams.get('farm_id') ?? '')?.find(
        (e) => e.summary.key.result_id === params.id,
      )
      if (!detail) return failure('未找到评价结果。', 404)
      return HttpResponse.json({ ...detail, can_review: !authorize(request, ['管理员']) })
    }),
    http.post(root + 'evaluations/:id/reviews', ({ request, params }) =>
      once(request, async () => {
        const input = (await request.json()) as Decision & { farm_id: string }
        if (
          !input ||
          Object.keys(input).some(
            (k) =>
              !['farm_id', 'previous_review_id', 'opinion', 'evidence_refs', 'verdict'].includes(k),
          ) ||
          !Object.prototype.hasOwnProperty.call(verdicts, input.verdict) ||
          typeof input.opinion !== 'string' ||
          !input.opinion.trim() ||
          !Array.isArray(input.evidence_refs) ||
          !input.evidence_refs.length
        )
          return failure('请核对复核意见、结论及依据。')
        const detail = load(input.farm_id)?.find((e) => e.summary.key.result_id === params.id)
        if (!detail) return failure('未找到评价结果。', 404)
        if (input.evidence_refs.some((ref) => !detail.evidence_refs.includes(ref)))
          return failure('依据不属于当前结果。')
        const previous = detail.reviews[detail.reviews.length - 1]?.review_id
        if (previous !== input.previous_review_id)
          return failure('已有新的复核记录，请重新查阅。', 409, 'REVIEW_CONFLICT')
        const denied = authorize(request, ['管理员'])
        if (denied) return denied
        const effective_verdict: Verdict = input.verdict
        const review: Review = {
          review_id: crypto.randomUUID(),
          actor_id: useAccountPreview().current!.id,
          decision: input,
          recorded_at: new Date().toISOString(),
          effective_verdict,
        }
        detail.reviews.push(review)
        detail.summary.effective_verdict = effective_verdict
        return HttpResponse.json(review, { status: 201 })
      }, ['管理员']),
    ),
  ]
}
