import { computed, type Ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { API_BASE } from '../api/client'

export function useReadiness(enabled: Readonly<Ref<boolean>>) {
  const probe = useQuery({
    enabled,
    queryKey: ['web-readiness', API_BASE],
    async queryFn({ signal }) {
      const response = await fetch(API_BASE + '/health/ready', {
        signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
        credentials: 'omit',
        cache: 'no-store',
        redirect: 'error',
      })
      if (response.status !== 200 || (await response.text()) !== '')
        throw Error('管理服务尚未就绪。')
      return true
    },
    retry: false,
    refetchInterval: 10000,
  })
  return {
    connecting: probe.isLoading,
    apiError: computed(() => probe.error.value?.message),
    retry: () => probe.refetch(),
  }
}
