import { computed } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { ElMessage } from 'element-plus'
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
      ElMessage.success('Mock 操作已完成')
    },
    onError: (error) => ElMessage.error(error.message),
  })
  return {
    data: query.data,
    error: query.error,
    loading: computed(() => query.isFetching.value || operation.isPending.value),
    operate: operation.mutate,
  }
}

export function useEnergyWorkbench() {
  const key = ['workbench', 'energy'] as const
  const cache = useQueryClient()
  const query = useQuery({
    queryKey: key,
    queryFn: workbenchApi.energy,
    enabled: WORKBENCH_MOCK,
    retry: false,
  })
  const operation = useMutation({
    mutationFn: (value: EnergyOperation) => workbenchApi.energyOperation(value),
    onSuccess: (data) => {
      cache.setQueryData(key, data)
      ElMessage.success('Mock 操作已完成')
    },
    onError: (error) => ElMessage.error(error.message),
  })
  return {
    data: query.data,
    error: query.error,
    loading: computed(() => query.isFetching.value || operation.isPending.value),
    operate: operation.mutate,
  }
}
