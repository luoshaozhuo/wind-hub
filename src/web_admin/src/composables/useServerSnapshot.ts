// App 级 Server State → Config Store 同步：Vue Query 持有全部配置/运行态
// 查询（1s refetchInterval），结果到达时推入
// configStore.syncFromServer；脏状态下 store 只补丁运行时字段。
import { computed, watch, type Ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { qk } from '../api/queryKeys'
import { fetchDefinitions, fetchSettings } from '../api/config'
import { fetchDevices } from '../api/devices'
import { fetchTasks } from '../api/tasks'
import { fetchSinks } from '../api/sinks'
import { fetchOverview } from '../api/monitoring'
import { useConfigStore } from '../stores/config'

const RUNTIME_REFETCH_MS = 1000

export function useServerSnapshot(
  overviewEnabled: Readonly<Ref<boolean>>,
  enabled: Readonly<Ref<boolean>>,
) {
  const configStore = useConfigStore()

  const settings = useQuery({ enabled, queryKey: qk.settings, queryFn: fetchSettings })
  const definitions = useQuery({ enabled, queryKey: qk.definitions, queryFn: fetchDefinitions })
  const devices = useQuery({
    enabled,
    queryKey: qk.devices,
    queryFn: () => fetchDevices(),
    refetchInterval: RUNTIME_REFETCH_MS,
  })
  const tasks = useQuery({
    enabled,
    queryKey: qk.tasks,
    queryFn: () => fetchTasks(),
    refetchInterval: RUNTIME_REFETCH_MS,
  })
  const sinks = useQuery({
    enabled,
    queryKey: qk.sinks,
    queryFn: fetchSinks,
    refetchInterval: RUNTIME_REFETCH_MS,
  })
  const overview = useQuery({
    queryKey: qk.overview,
    enabled: overviewEnabled,
    queryFn: fetchOverview,
    refetchInterval: RUNTIME_REFETCH_MS,
  })

  watch(
    () => settings.data.value,
    (data) => data && configStore.syncFromServer({ settings: data }),
    { immediate: true },
  )
  watch(
    () => definitions.data.value,
    (data) => data && configStore.syncFromServer({ definitions: data }),
  )
  watch(
    () => devices.data.value,
    (data) => data && configStore.syncFromServer({ devices: data.items }),
  )
  watch(
    () => tasks.data.value,
    (data) => data && configStore.syncFromServer({ tasks: data.items }),
  )
  watch(
    () => sinks.data.value,
    (data) => data && configStore.syncFromServer({ sinks: data }),
  )
  watch(
    () => overview.data.value,
    (data) => data && configStore.syncFromServer({ overview: data }),
  )

  const queries = computed(() => [
    settings,
    definitions,
    devices,
    tasks,
    sinks,
    ...(overviewEnabled.value ? [overview] : []),
  ])
  // connecting / apiError 只是状态信号，不得用于卸载业务页面：
  // API 失败时业务结构仍以 Store 默认值 / 最后一次有效数据渲染。
  const connecting = computed(() => queries.value.some((q) => q.isPending.value))
  const apiError = computed(
    () => queries.value.find((q) => q.isError.value)?.error.value?.message || '',
  )

  function retry() {
    for (const q of queries.value) void q.refetch()
  }

  return { connecting, apiError, retry, settingsPending: settings.isPending }
}
