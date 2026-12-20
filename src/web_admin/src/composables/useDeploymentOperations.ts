import { computed, ref, watch } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { deploymentAction, deployment, updateDeployment } from '../api/deployment'
import { audit } from '../api/audit'
import { ApiError } from '../api/client'
import { useSession } from '../stores/session'
import { feedback } from './feedback'
import {
  getHostReachability,
  OVERVIEW_REFRESH_MS,
  type Lifecycle,
  type Runtime,
} from '../domain/overview'
import type { Compose, Role } from '../domain/composeDeployment'

/** 同一风场的部署观测、动作和不确定回执核查共享一份查询缓存。 */
export function useDeploymentOperations(farm: string, close: () => void) {
  const key = ['workbench', 'overview', farm] as const
  const cache = useQueryClient()
  const activeOperation = ref<string | null>(null)
  const refreshingForOperation = ref(false)
  const confirming = ref(false)
  const uncertain = ref<Record<string, { target: Runtime; label: string }>>({})
  const resultRuntime: Record<Exclude<Lifecycle, 'install'>, Runtime> = {
    start: 'running',
    stop: 'stopped',
    delete: 'not-installed',
  }
  const verb: Record<Exclude<Lifecycle, 'install'>, string> = {
    start: '启动',
    stop: '停止',
    delete: '删除',
  }
  const {
    data: observations,
    dataUpdatedAt,
    isPending,
    error,
    refetch,
  } = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => deployment(farm, signal),
    retry: false,
    refetchInterval: computed(() =>
      activeOperation.value || refreshingForOperation.value ? false : OVERVIEW_REFRESH_MS,
    ),
    refetchIntervalInBackground: true,
  })
  const account = useSession()
  const data = observations
  async function storeCompose(value: Compose, action: string, target: string) {
    const expected = data.value
    const result = await updateDeployment(farm, expected, value)
    await cache.cancelQueries({ queryKey: key })
    cache.setQueryData(key, result)
    audit.record({
      actor: account.current?.name ?? '当前会话',
      category: '部署',
      action,
      target,
      result: '成功',
    })
  }
  async function addInstance(hostname: string, address: string, role: Role, instance?: string) {
    await deploymentAction(farm, data.value, 'install', { hostname, address, role, instance })
    await refetch()
    audit.record({
      actor: account.current?.name ?? '当前会话',
      category: '部署',
      action: '部署',
      target: hostname + ' / ' + role,
      result: '成功',
    })
  }
  const operation = useMutation({
    retry: false,
    mutationFn: ({
      id,
      address,
      action,
    }: {
      id: string
      address: string
      action: Exclude<Lifecycle, 'install'>
      label: string
    }) => deploymentAction(farm, data.value, action, { id, address }),
    onMutate: async ({ id }) => {
      activeOperation.value = id
      await cache.cancelQueries({ queryKey: key })
    },
    onSuccess: (_, input) => {
      if (input.action === 'delete') {
        close()
      }
      audit.record({
        actor: account.current?.name ?? '当前会话',
        category: '部署',
        action: verb[input.action],
        target: input.label,
        result: '成功',
      })
      feedback.success(verb[input.action] + '完成')
      void refetch()
      void cache.invalidateQueries({ queryKey: ['workbench', 'admin'] })
      void cache.invalidateQueries({ queryKey: ['workbench', 'overview-logs', farm, input.id] })
    },
    onError: (err, input) => {
      if (!(err instanceof ApiError) || err.status === 0 || err.status >= 500) {
        uncertain.value[input.id] = { target: resultRuntime[input.action], label: input.label }
        feedback.warning('操作结果待确认，不会自动重发。')
      } else {
        feedback.error(err.message)
      }
      void refetch()
    },
    onSettled: () => {
      activeOperation.value = null
    },
  })
  watch(dataUpdatedAt, () => {
    for (const [id, item] of Object.entries(uncertain.value)) {
      const current = data.value?.units.find((entry) => entry.id === id)
      if (
        !current ||
        getHostReachability(data.value?.hosts ?? [], current.hostId) !== 'reachable' ||
        current.runtime !== item.target
      )
        continue
      delete uncertain.value[id]
      void cache.invalidateQueries({ queryKey: ['workbench', 'admin'] })
      feedback.success(item.label + '：已核实当前状态')
    }
  })
  const busy = computed(
    () => operation.isPending.value || confirming.value || refreshingForOperation.value,
  )

  return {
    data,
    dataUpdatedAt,
    isPending,
    error,
    refetch,
    storeCompose,
    addInstance,
    operation,
    uncertain,
    confirming,
    refreshingForOperation,
    busy,
    verb,
  }
}
