import { computed, ref, type Ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { taskRuntime } from '../api/taskRuntime'
import { type Table, taskTable } from '../native-config/catalog'
import { nativeDraft, nativeFarm } from '../native-config/store'
import { confirmAction } from './useEditGuard'
import { feedback } from './feedback'
import { useAuditAttempt } from './useAuditAttempt'

export function useTaskRuntime(table: Ref<Table>) {
  const isTask = computed(() => Object.values(taskTable).some((t) => t === table.value))
  const pending = ref('')
  const audit = useAuditAttempt()
  const key = computed(
    () => ['task-runtime', nativeFarm.value, table.value, nativeDraft.value?.hash ?? ''] as const,
  )
  const query = useQuery({
    queryKey: key,
    enabled: computed(() => isTask.value && !!nativeFarm.value && !!nativeDraft.value),
    queryFn: ({ queryKey: [, farm, t, hash], signal }) =>
      taskRuntime(farm, t, hash, undefined, signal),
    retry: false,
    refetchInterval: 1000,
  })
  const states = computed(() => new Map(query.data.value?.map((s) => [s.id, s])))
  function status(id: string) {
    const state = states.value.get(id)
    if (query.isError.value) return '状态未知'
    if (!state) return '读取中'
    return state.reason || (state.running ? '运行中' : '已停止')
  }
  function allowed(id: string) {
    return !!states.value.get(id)?.ready && !query.isError.value && !pending.value
  }
  async function toggle(id: string) {
    if (!allowed(id)) return
    const scope = key.value
    const [, farm, t, hash] = scope
    const running = states.value.get(id)!.running
    const label = running ? '停止' : '启动'
    pending.value = id
    try {
      if (running)
        try {
          await confirmAction('停止任务 ' + id + '？', '确认停止', {
            type: 'warning',
            confirmButtonText: '停止',
          })
        } catch {
          return
        }
      if (scope !== key.value) return
      const record = audit(label + '任务', farm + ' / ' + id, '操作')
      try {
        await taskRuntime(farm, t, hash, { id, action: running ? 'stop' : 'start' })
        record('成功')
      } catch (e) {
        record('失败')
        feedback.error((e as Error).message)
      }
      await query.refetch()
    } finally {
      pending.value = ''
    }
  }
  return { isTask, states, status, allowed, toggle, pending }
}
