import { computed, ref, type Ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import {
  taskRuntime,
  runtimePath,
  type Check,
  type Receipt,
  type RuntimeTable,
  type TaskState,
} from '../api/taskRuntime'
import { ApiError } from '../api/client'
import { resource } from '../api/resource'
import { taskTable } from '../native-config/catalog'
import { nativeDraft, nativeFarm } from '../native-config/store'
import { confirmChange } from './useEditGuard'
import { feedback } from './feedback'

// 操作与组件生命周期分离。重返页面只能查询原操作，不能自动重发。
const unresolved = ref(new Map<string, string>())
function executable(state?: TaskState) {
  return !!(
    state?.ready &&
    state.enabled &&
    state.runtime_instance_id &&
    state.observed_at &&
    state.actions.length === 1 &&
    (typeof state.running === 'boolean' ||
      (state.desired === 'RUNNING' && state.actions[0] === 'stop'))
  )
}
export function useTaskRuntime(
  table: Readonly<Ref<RuntimeTable>>,
  visible?: Readonly<Ref<boolean>>,
) {
  const isTask = computed(
    () =>
      table.value === 'task_evaluation' || Object.values(taskTable).some((t) => t === table.value),
  )
  const pending = ref('')
  const key = computed(
    () => ['task-runtime', nativeFarm.value, table.value, nativeDraft.value?.hash ?? ''] as const,
  )
  const query = useQuery({
    queryKey: key,
    enabled: computed(
      () => visible?.value !== false && isTask.value && !!nativeFarm.value && !!nativeDraft.value,
    ),
    queryFn: ({ queryKey: [, farm, t, hash], signal }) => taskRuntime(farm, t, hash, signal),
    retry: false,
    refetchInterval: 1000,
  })
  const states = computed(() => new Map(query.data.value?.map((s) => [s.id, s])))
  const identity = (id: string) => JSON.stringify([nativeFarm.value, table.value, id])
  function status(id: string) {
    const state = states.value.get(id)
    if (unresolved.value.has(identity(id))) return '待核对'
    if (query.isError.value) return '状态未知'
    if (!state) return query.isFetching.value ? '读取中' : '状态未知'
    if (state.actual === 'WAITING') return '等待数据'
    return (
      state.reason || (state.running === null ? '状态未知' : state.running ? '运行中' : '已停止')
    )
  }
  function allowed(id: string) {
    return (
      !pending.value &&
      (unresolved.value.has(identity(id)) ||
        (!query.isError.value && executable(states.value.get(id))))
    )
  }
  async function toggle(id: string) {
    if (!allowed(id)) return
    const scope = key.value
    const [, farm, t, hash] = scope
    const target = identity(id)
    let operation = unresolved.value.get(target)
    pending.value = id
    try {
      if (!operation) {
        const initial = states.value.get(id)!
        const action = initial.actions[0]
        const label = action === 'stop' ? '停止' : '启动'
        const check = await resource<Check>('confirmations', {
          action: 'admin.runtime.tasks',
          farm_id: farm,
          base_digest: hash,
          payload: { table: t, id, action },
        })
        const item = check.targets[0]
        const matches = (s?: TaskState) =>
          executable(s) &&
          s?.id === id &&
          s.service_id === initial.service_id &&
          s.runtime_instance_id === initial.runtime_instance_id &&
          s.running === initial.running &&
          s.actions[0] === action &&
          s.actual === initial.actual &&
          s.desired === initial.desired
        if (scope !== key.value) return
        if (
          !matches(item) ||
          check.count !== 1 ||
          check.version !== hash ||
          check.farm_id !== farm ||
          !check.confirmation_id
        )
          throw Error('任务基准已变化，请重新核对。')
        if (
          !(await confirmChange(
            label + '任务 ' + id,
            '风场 ' +
              farm +
              '，服务 ' +
              item.service_id +
              '，实例 ' +
              item.runtime_instance_id +
              '。当前' +
              status(id) +
              '，采样时间 ' +
              item.observed_at +
              '。仅' +
              label +
              '此任务。',
            label + '任务',
          ))
        )
          return
        if (scope !== key.value) return
        if (
          query.isError.value ||
          !matches(states.value.get(id)) ||
          !(Date.parse(check.expires_at) > Date.now())
        )
          throw Error('核对单已失效，请刷新。')
        operation = crypto.randomUUID()
        unresolved.value.set(target, operation)
        try {
          const accepted = await resource<Receipt>(
            runtimePath(farm, t, hash),
            { id, action, confirmation_id: check.confirmation_id },
            undefined,
            'POST',
            operation,
          )
          if (accepted.operation_id !== operation) throw Error('操作编号不匹配。')
        } catch (e) {
          if (e instanceof ApiError && e.status >= 400 && e.status < 500 && e.status !== 408)
            unresolved.value.delete(target)
          throw e
        }
      }
      const receipt = await resource<Receipt>(`operations/${encodeURIComponent(operation)}`)
      const item = receipt.items.find((s) => s.target_id === id)
      if (
        receipt.operation_id !== operation ||
        !item ||
        !['SUCCEEDED', 'FAILED', 'REJECTED'].includes(receipt.state)
      )
        throw Error('操作尚未核实。')
      unresolved.value.delete(target)
      if (scope !== key.value) return
      if (receipt.state !== 'SUCCEEDED') feedback.error(item.reason || '任务操作未完成。')
      else feedback.info('任务操作已完成，运行状态以最新读取为准。')
    } catch (e) {
      if (scope === key.value) {
        if (unresolved.value.has(target)) feedback.warning('结果待核对，请查询原操作 ' + operation)
        else feedback.error((e as Error).message)
      }
    } finally {
      if (scope === key.value) await query.refetch()
      pending.value = ''
    }
  }
  return { isTask, states, status, allowed, toggle, pending }
}
