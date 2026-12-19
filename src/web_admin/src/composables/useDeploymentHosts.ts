import { computed, type Ref } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { deployment, updateDeployment } from '../api/deployment'
import type { Node } from '../domain/composeDeployment'
import type { CheckResult } from '../domain/hostRegistration'
import { resource } from '../api/resource'

export function useDeploymentHosts(scope: Ref<string>, enabled: Ref<boolean>) {
  const client = useQueryClient()
  const key = computed(() => ['admin', 'hosts', scope.value])
  const query = useQuery({
    queryKey: key,
    enabled,
    queryFn: ({ signal }) => deployment(scope.value, signal),
    retry: false,
    refetchOnWindowFocus: false,
  })
  const plan = computed(() => query.data.value?.compose)
  const rows = computed(() => plan.value?.nodes ?? [])
  async function save(nodes: Node[]) {
    const expected = plan.value
    if (!expected) throw Error('未能读取服务器清单，请重新加载。')
    const id = key.value
    const result = await updateDeployment(scope.value, query.data.value, { ...expected, nodes })
    await client.cancelQueries({ queryKey: id })
    client.setQueryData(id, result)
  }
  return { rows, save, query, plan }
}
export const checkRegistration = (farm: string, node: Node, previous?: string) =>
  resource<CheckResult[]>('admin/runtime/registration', { farm, node, previous })
