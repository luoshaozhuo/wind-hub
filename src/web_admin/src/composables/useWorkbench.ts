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

export function useEnergyWorkbench(farm: string) {
  const key = ['workbench', 'energy', farm] as const
  const cache = useQueryClient()
  const query = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => workbenchApi.energy(farm, signal),
    refetchInterval: 1000,
    enabled: !!farm,
    gcTime: 0,
    retry: false,
  })
  const operation = useMutation({
    mutationFn: (value: EnergyOperation) => {
      if (query.data.value?.writable !== true || query.isError.value)
        throw Error('当前风场暂不可操作。')
      return workbenchApi.energyOperation(farm, value)
    },
    onSuccess: async (data) => {
      await cache.cancelQueries({ queryKey: key })
      cache.setQueryData(key, data)
    },
    onError: (error) => feedback.error(error.message),
  })
  return {
    data: query.data,
    error: query.error,
    loading: computed(
      () =>
        query.isLoading.value ||
        operation.isPending.value ||
        query.isError.value ||
        query.data.value?.writable !== true,
    ),
    operate: operation.mutate,
  }
}
