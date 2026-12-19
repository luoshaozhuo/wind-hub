import { sendEnergy, type CheckedEnergy } from '../api/energyControl'
import { computed } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { feedback } from '../composables/feedback'

import { workbenchApi } from '../api/workbench'
import type { AdminOperation } from '../domain/workbench'

export function useAdminWorkbench(farm: string) {
  const key = ['workbench', 'admin', farm] as const
  const cache = useQueryClient()
  const query = useQuery({
    queryKey: key,
    queryFn: () => workbenchApi.admin(farm),
    enabled: !!farm,

    retry: false,
  })
  const operation = useMutation({
    mutationFn: (value: AdminOperation) =>
      workbenchApi.adminOperation(farm, value, query.data.value!),
    onSuccess: (data) => {
      cache.setQueryData(key, data)
      void cache.invalidateQueries({ queryKey: ['workbench', 'overview'] })
      feedback.success('操作已完成')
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
    mutationFn: (value: CheckedEnergy) => {
      if (
        query.data.value?.writable !== true ||
        query.isError.value ||
        query.data.value.config_hash !== value.check.config_hash ||
        farm !== value.check.farm_id
      )
        throw Error('当前风场或配置已变化，请重新核对。')
      return sendEnergy(value)
    },
    retry: false,
    onSuccess: async (_, intent) => {
      feedback.success(
        intent.action === 'energy.enable'
          ? '已核对运行使能回执。'
          : '目标请求已受理，请核对实际执行与设备反馈。',
      )
      await cache.invalidateQueries({ queryKey: key })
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
