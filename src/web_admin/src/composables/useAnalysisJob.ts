import { onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { resource } from '../api/resource'
import { readAll } from '../api/pages'
import {
  explorationMethods,
  type AnalysisResult,
  type Method,
  type Selection,
  type AnalysisSeries,
} from '../domain/exploration'
type Plan = {
  farm_id: string
  plan_id: string
  version: number
  method: Method
  params: { parameter: number }
  name: string
}
export type AnalysisJob = {
  farm_id: string
  plan_id: string
  version: number
  job_id: string
  dataset_version: string
  state: 'pending' | 'running' | 'completed' | 'cancelled' | 'failed'
  progress: number
  result?: AnalysisResult
  message?: string
}
export function useAnalysisJob(
  input: () => {
    farm: string
    selection: Selection
    series?: AnalysisSeries
    method: Method
    parameter: number
  },
) {
  const result = shallowRef<AnalysisResult>(),
    error = ref(''),
    running = ref(false),
    progress = ref(0),
    job = shallowRef<AnalysisJob>(),
    cancelling = ref(false)
  let controller: AbortController | undefined
  function clear() {
    controller?.abort()
    controller = undefined
    job.value = undefined
    result.value = undefined
    error.value = ''
    running.value = false
    progress.value = 0
    cancelling.value = false
  }
  watch(input, clear, { deep: true, flush: 'sync' })
  onBeforeUnmount(clear)
  async function run() {
    const { farm: farm_id, selection, method, parameter, series } = input()
    if (!series || running.value) return
    clear()
    controller = new AbortController()
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(120000)])
    running.value = true
    try {
      const query = `?farm_id=${encodeURIComponent(farm_id)}` as const
      const plans = await readAll<Plan>(`analysis/plans${query}`, signal)
      const matches = (p: Plan) =>
        p.farm_id === farm_id &&
        p.method === method &&
        p.params?.parameter === parameter &&
        !!p.plan_id &&
        Number.isInteger(p.version) &&
        p.version > 0
      const plan =
        plans.find(matches) ??
        (await resource<Plan>(
          'analysis/plans',
          { farm_id, name: explorationMethods[method], method, params: { parameter } },
          signal,
        ))
      if (!matches(plan)) throw Error('分析方案版本或参数不一致。')
      const { plan_id, version } = plan
      const dataset_version = series.datasetVersion
      const initial = await resource<AnalysisJob>(
        'analysis/jobs',
        { farm_id, plan_id, version, dataset_version, selection },
        signal,
      )
      let row = initial
      for (;;) {
        signal.throwIfAborted()
        if (
          !row.job_id ||
          row.job_id !== initial.job_id ||
          row.farm_id !== farm_id ||
          row.plan_id !== plan_id ||
          row.version !== version ||
          row.dataset_version !== dataset_version ||
          !Number.isFinite(row.progress) ||
          row.progress < 0 ||
          row.progress > 1
        )
          throw Error('分析任务的范围、版本或进度不匹配。')
        job.value = row
        progress.value = Math.round(row.progress * 100)
        if (row.state === 'cancelled') {
          error.value = '任务已取消。'
          return
        }
        if (row.state === 'failed') throw Error(row.message || '分析未完成。')
        if (row.state === 'completed') {
          if (
            !row.result ||
            !Array.isArray(row.result.series) ||
            !Array.isArray(row.result.metrics)
          )
            throw Error('分析结果不完整。')
          result.value = row.result
          return
        }
        if (!['pending', 'running'].includes(row.state)) throw Error('未知任务状态。')
        await new Promise((resolve) => setTimeout(resolve, 400))
        row = await resource<AnalysisJob>(
          `analysis/jobs/${encodeURIComponent(row.job_id)}${query}`,
          undefined,
          signal,
        )
      }
    } catch (e) {
      if (!signal.aborted || signal.reason?.name === 'TimeoutError')
        error.value = e instanceof Error ? e.message : '分析未完成。'
    } finally {
      if (!signal.aborted || signal.reason?.name === 'TimeoutError') running.value = false
    }
  }
  async function cancel() {
    const current = job.value,
      signal = controller?.signal
    if (!current || !running.value || cancelling.value || !signal) return
    cancelling.value = true
    try {
      await resource(
        `analysis/jobs/${encodeURIComponent(current.job_id)}/cancel`,
        { farm_id: current.farm_id },
        signal,
      )
    } catch (e) {
      if (!signal.aborted && running.value)
        error.value = e instanceof Error ? e.message : '取消未确认。'
    } finally {
      if (!signal.aborted) cancelling.value = false
    }
  }
  return { result, error, running, progress, job, run, cancel, cancelling }
}
