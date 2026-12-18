import { computed } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { feedback } from '../composables/feedback'

import { WORKBENCH_MOCK, workbenchApi } from '../api/workbench'
import type { AdminOperation, EnergyOperation } from '../domain/workbench'

export function useAdminWorkbench() {
  const key = ['workbench', 'admin'] as const
  const cache = useQueryClient()
  const query = useQuery({
    queryKey: key,
    queryFn: workbenchApi.admin,
    enabled: WORKBENCH_MOCK,
    retry: false,
  })
  const operation = useMutation({
    mutationFn: (value: AdminOperation) => workbenchApi.adminOperation(value),
    onSuccess: (data) => {
      cache.setQueryData(key, data)
      void cache.invalidateQueries({ queryKey: ['workbench', 'overview'] })
      feedback.success('Mock 操作已完成')
    },
    onError: (error) => feedback.error(error.message),
  })
  return {
    data: query.data,
    error: query.error,
    loading: computed(() => query.isFetching.value || operation.isPending.value),
    operate: operation.mutate,
  }
}

export function useEnergyWorkbench(farm: string, seeded: () => boolean) {
  const key = ['workbench', 'energy', farm] as const
  const cache = useQueryClient()
  const query = useQuery({
    queryKey: key,
    queryFn: () => workbenchApi.energy(farm),
    refetchInterval: (query) =>
      query.state.data?.devices.some((unit) => unit.monitor.restartAt != null) ? 1000 : false,
    refetchIntervalInBackground: true,
    enabled: computed(() => WORKBENCH_MOCK && seeded()),
    retry: false,
  })
  const operation = useMutation({
    mutationFn: (value: EnergyOperation) => {
      if (!seeded()) throw new Error('当前风场未接入能量管理 Mock。')
      return workbenchApi.energyOperation(farm, value)
    },
    onSuccess: (data) => cache.setQueryData(key, data),
    onError: (error) => feedback.error(error.message),
  })
  return {
    data: query.data,
    error: query.error,
    loading: computed(() => query.isFetching.value || operation.isPending.value),
    operate: operation.mutate,
  }
}
