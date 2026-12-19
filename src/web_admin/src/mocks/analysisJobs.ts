import { http, HttpResponse } from 'msw'
import { accountRoles } from '../domain/admin'
import { authorize, failure, once, sessionHeaders } from './authorization'
import { paginate } from './pagination'
import {
  analyzeSeries,
  explorationMethods,
  windowSizes,
  type Selection,
  type Method,
} from '../domain/exploration'
import { parameterOptionsFor } from '../domain/analysisBoard'
import { mockSeries } from './exploration'
import type { AnalysisJob } from '../composables/useAnalysisJob'
type Plan = {
  name: string
  method: Method
  farm_id: string
  plan_id: string
  version: number
  params: { parameter: number }
}
const root = '*/api/v1/analysis/'
const owner = () => sessionHeaders()['X-CSRF-Token']
const checked = (request: Request) => new URL(request.url).searchParams.get('farm_id')
export function analysisHandlers(available: (farm: string) => Promise<boolean>) {
  const plans = new Map<string, { owner: string; plan: Plan }>(),
    jobs = new Map<string, { owner: string; job: AnalysisJob }>()
  return [
    http.get(
      root + 'plans',
      ({ request }) =>
        authorize(request, accountRoles) ??
        paginate(
          request,
          [...plans.values()]
            .filter((r) => r.owner === owner() && r.plan.farm_id === checked(request))
            .map((r) => r.plan),
        ),
    ),
    http.post(root + 'plans', ({ request }) =>
      once(request, async () => {
        const { name, method, farm_id, params } = (await request.json()) as Plan
        if (
          !name?.trim() ||
          !farm_id ||
          !Object.prototype.hasOwnProperty.call(explorationMethods, method) ||
          !Number.isFinite(params?.parameter)
        )
          return failure('分析方法或参数无效。')
        const options = parameterOptionsFor(method)
        if (options.length && !options.includes(params.parameter))
          return failure('参数超出可选范围。')
        const plan = { name, method, farm_id, params, plan_id: crypto.randomUUID(), version: 1 }
        plans.set(plan.plan_id, { owner: owner(), plan })
        return HttpResponse.json(plan, { status: 201 })
      }),
    ),
    http.post(root + 'jobs', ({ request }) =>
      once(request, async () => {
        const { farm_id, plan_id, version, dataset_version, selection } =
          (await request.json()) as AnalysisJob & { selection: Selection }
        const row = plans.get(plan_id)
        if (
          !row ||
          row.owner !== owner() ||
          row.plan.farm_id !== farm_id ||
          row.plan.version !== version
        )
          return failure('分析方案已失效。', 409, 'CONFLICT')
        if (
          !['WTG-01', 'WTG-02'].includes(selection?.device) ||
          !['power', 'load'].includes(selection.signal) ||
          !windowSizes.includes(selection.length) ||
          ![0, 30, 60].includes(selection.start)
        )
          return failure('样本范围无效。')
        const series = mockSeries(selection)
        if (
          dataset_version !== series.datasetVersion ||
          !(await available(farm_id)) ||
          row.owner !== owner()
        )
          return failure('样本版本已变化。', 409, 'CONFLICT')
        const job: AnalysisJob = {
          job_id: crypto.randomUUID(),
          farm_id,
          plan_id,
          version,
          dataset_version,
          state: 'running',
          progress: 0,
        }
        jobs.set(job.job_id, { owner: owner(), job })
        setTimeout(() => {
          if (job.state !== 'running') return
          try {
            job.result = analyzeSeries(
              selection,
              row.plan.method,
              row.plan.params.parameter,
              series,
            )
            job.state = 'completed'
            job.progress = 1
          } catch (e) {
            job.state = 'failed'
            job.message = e instanceof Error ? e.message : '计算失败。'
          }
        }, 600)
        return HttpResponse.json(job, { status: 202 })
      }),
    ),
    http.get(root + 'jobs/:id', ({ request, params }) => {
      const denied = authorize(request, accountRoles)
      if (denied) return denied
      const entry = jobs.get(String(params.id))
      return entry && entry.owner === owner() && entry.job.farm_id === checked(request)
        ? HttpResponse.json(entry.job)
        : failure('找不到分析任务。', 404)
    }),
    http.post(root + 'jobs/:id/cancel', ({ request, params }) =>
      once(request, async () => {
        const entry = jobs.get(String(params.id))
        const { farm_id } = (await request.json()) as { farm_id: string }
        if (!entry || entry.owner !== owner() || entry.job.farm_id !== farm_id)
          return failure('找不到分析任务。', 404)
        if (entry.job.state !== 'running') return failure('任务已经结束。', 409, 'CONFLICT')
        entry.job.state = 'cancelled'
        return HttpResponse.json(entry.job)
      }),
    ),
  ]
}
