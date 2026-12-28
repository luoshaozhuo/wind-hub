import { isDemo, delay, windows, demoDevices, demoTasks } from './evaluationDemo'
import { http, HttpResponse } from 'msw'
import type { Bucket, Detail, Summary, Window } from '../api/evaluations'
import { accountRoles } from '../domain/admin'
import { authorize, failure } from './authorization'
import { paginate } from './pagination'

const root = '*/api/'
function demo(farm_id: string, config_hash: string) {
  const end = Math.floor(Date.now() / 60000) * 60000
  const simulation = isDemo(farm_id)
  return Array.from({ length: simulation ? demoDevices.length * 104 : 48 }, (_, i): Detail => {
    const entry = demoDevices[i % demoDevices.length]
    const wind = entry.task.delivery === 'wind'
    const continuous = !simulation && i % 2 === 1
    const device = simulation ? entry.device : farm_id
    const round = Math.floor(i / demoDevices.length)
    const start =
      end -
      (simulation
        ? (round < 4 ? round * 1.5 : 7 + (round - 4) * 3.6) * 86400000 +
          (1 + (i % demoDevices.length)) * 180000
        : (i + 1) * 120000)
    const window = {
      start: new Date(start).toISOString(),
      end: new Date(start + (simulation ? 22000 : 60000)).toISOString(),
    }
    if (simulation)
      windows.set(
        [device, new Date(start - 30000).toISOString(), new Date(start + 52000).toISOString()].join(
          '/',
        ),
        i,
      )
    const value = simulation
      ? delay(i)
      : i % 11 === 0
        ? null
        : continuous
          ? 5 + (i % 7)
          : 1 + (i % 9) / 4
    const threshold = simulation ? 5 : continuous ? 8 : 2
    const original_verdict = value === null ? 'INCOMPLETE' : value <= threshold ? 'PASS' : 'FAIL'
    const event_id = farm_id + '-' + start
    const summary: Summary = {
      key: { farm_id, result_id: 'online-' + event_id },
      event_id,
      target_id: device,
      target_scope: simulation ? 'DEVICE' : 'FARM',
      window,
      rule_id: simulation ? entry.task.rule : continuous ? 'demo-tracking' : 'demo-response',
      basis_version: simulation ? '1' : 'demo-1',
      algorithm_id: simulation
        ? wind
          ? 'tracking'
          : 'response'
        : continuous
          ? 'continuous'
          : 'response',
      config_hash,
      computed_at: window.end,
      quality: value === null ? 'unavailable' : 'good',
      batch_id: 'online',
      task_id: simulation ? entry.task.id : 'demo',
      source: 'ONLINE',
      algorithm_hash: 'demo',
      sample_count: simulation ? (value === null ? '203' : '220') : '600',
      expected_count: simulation ? '220' : '600',
      original_verdict,
      effective_verdict: original_verdict,
      event_type: simulation
        ? wind
          ? 'tracking'
          : 'response'
        : continuous
          ? 'continuous'
          : 'response',
      ongoing: false,
      reason: value === null ? '样本覆盖不足' : value > threshold ? '超过工程阈值' : '满足工程阈值',
      metrics: [
        {
          name: simulation ? 'delay_s' : continuous ? '最大偏差' : '响应延迟',
          value,
          threshold,
          unit: continuous ? 'kW' : 's',
          quality: value === null ? 'BAD' : 'GOOD',
          observed_at: window.end,
          verdict: original_verdict,
        },
      ],
    }
    const conditions = simulation ? [{ ...summary.metrics[0] }] : []
    if (simulation) {
      const extra: [string, number | null, string][] = [
        ['direction', i % 2 ? -1 : 1, '1'],
        ['amplitude', 350000, 'W'],
        ['rise_time_s', value == null ? null : 0.8, 's'],
        ['settling_time_s', value == null ? null : value + 3.2, 's'],
        ['rate', value == null ? null : 350000, 'W/s'],
        ['overshoot', value == null ? null : 0.045, '1'],
        ['steady_error', value == null ? null : 0.2, 'W'],
        ['oscillations', value == null ? null : 1, '1'],
        ['wind_mean', 9.31, 'm/s'],
        ['turbulence', 0.0076, '1'],
        ['wind_trend', 0.001, 'm/s²'],
      ]
      for (const [name, v, unit] of wind ? extra : extra.slice(0, 8))
        summary.metrics.push({
          name,
          value: v,
          unit,
          quality: v == null ? 'unavailable' : 'good',
          observed_at: window.end,
          verdict: '',
        })
    }
    return {
      summary,
      conditions,

      evidence_refs: ['sample-' + event_id],
      gaps:
        value === null
          ? simulation
            ? [
                {
                  start: new Date(start + 6300).toISOString(),
                  end: new Date(start + 8000).toISOString(),
                },
              ]
            : [window]
          : [],
      replay_available: true,
      config_hash,
      algorithm_version: simulation ? '1' : 'demo-1',
      clause_id: simulation ? '有功阶跃响应' : '内部工程基准',
      cycle_ids: [],
      command_ids: [],
      request_ids: [],
      timing_evidence: [],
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
    if (!ledger.has(farm)) {
      const entries = demo(farm, version())
      ledger.set(farm, entries)
    }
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
          (q.has('batch_id') ? s.batch_id === q.get('batch_id') : true) &&
          (!q.has('trial_id') || s.trial_id === q.get('trial_id')) &&
          (!q.has('target_scope') ||
            q.get('target_scope')?.toUpperCase() === s.target_scope.toUpperCase()) &&
          (!q.has('target_ids') || q.getAll('target_ids').includes(s.target_id)) &&
          (!q.has('verdicts') || q.getAll('verdicts').includes(s.effective_verdict)),
      )
    if (q.get('coverage_only') === '1') {
      const groups = new Map<string, typeof items>()
      for (const r of items) {
        const key = [r.target_id, r.task_id, Math.floor(Date.parse(r.window.start) / 60000)].join(
          '/',
        )
        groups.set(key, [...(groups.get(key) ?? []), r])
      }
      return paginate(
        request,
        [...groups.values()].map((group) => {
          const r = group[0],
            at = Math.floor(Date.parse(r.window.start) / 60000) * 60000
          return {
            target_id: r.target_id,
            task_id: r.task_id,
            window: { start: new Date(at).toISOString(), end: new Date(at + 60000).toISOString() },
            status: 'COMPLETE',
            samples: 600,
            revision: 1,
            event_count: group.length,
            pending_count: 0,
            checked_at: to,
            algorithm: 'tracking',
          }
        }),
      )
    }
    if (stats)
      return HttpResponse.json({
        buckets: statistics(items, { start: from, end: to }),
        snapshot: farm + '-' + entries.length,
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
      return HttpResponse.json(detail)
    }),
    http.get(root + 'evaluation-tasks', ({ request }) => {
      const farm = new URL(request.url).searchParams.get('farm_id') ?? ''
      return configured(farm)
        ? HttpResponse.json({
            items: isDemo(farm)
              ? demoTasks.map(({ id, targets }) => ({ id, targets, level: 'DEVICE' }))
              : [{ id: 'demo', targets: [farm], level: 'FARM' }],
            version: version(),
          })
        : failure('风场不可用。', 404)
    }),
    http.get(root + 'evaluation-operations', () => HttpResponse.json({ items: [] })),
    ...['replays', 'evaluation-deletions'].map((path) =>
      http.post(root + path, () => failure('预览环境不执行历史写入。', 403)),
    ),
  ]
}
