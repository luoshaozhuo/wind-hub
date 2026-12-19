import { http, HttpResponse } from 'msw'
import { accountRoles } from '../domain/admin'
import {
  contextKey,
  contextFrom,
  graph,
  groupError,
  isEditable,
  type Groups,
} from '../domain/energyParameterFlow'
import { authorize, failure, once } from './authorization'

function valid(groups: Groups) {
  if (!groups || typeof groups !== 'object' || Array.isArray(groups)) return false
  return Object.entries(groups).every(([key, group]) => {
    const c = contextFrom(key)
    return (
      contextKey(c) === key &&
      (c.id === 'global' || graph.some(([id]) => id === c.id && isEditable(id))) &&
      group?.values &&
      typeof group.values === 'object' &&
      !Array.isArray(group.values) &&
      !groupError(c, group)
    )
  })
}
export function parameterDraftHandlers(knownFarm: (id: string) => boolean, digest: () => string) {
  const route = '*/api/v1/energy/draft'
  function access(
    farm_id: string,
    base_digest: string,
    write?: { revision: number; groups: Groups },
  ) {
    if (!farm_id || !knownFarm(farm_id) || base_digest !== digest())
      return failure('当前风场或工作库版本已变化，请重新打开。', 409, 'CONFLICT')
    const key = JSON.stringify(['windhub.energy-parameter-flow.v3', farm_id, base_digest])
    try {
      const current = JSON.parse(localStorage.getItem(key) ?? '{"revision":0,"groups":{}}')
      if (!Number.isSafeInteger(current.revision) || current.revision < 0 || !valid(current.groups))
        return failure('草稿损坏，请核对。')
      const scope = { farm_id, base_digest }
      if (!write)
        return HttpResponse.json({ ...scope, revision: current.revision, groups: current.groups })
      if (write.revision !== current.revision)
        return failure('草稿已被修改，请重新打开并核对。', 409, 'CONFLICT')
      if (!valid(write.groups)) return failure('参数组无效。')
      const next = { revision: current.revision + 1, groups: write.groups }
      localStorage.setItem(key, JSON.stringify(next))
      return HttpResponse.json({ ...scope, ...next })
    } catch {
      return failure('无法读写草稿，请检查参数及本地存储。')
    }
  }
  return [
    http.get(route, ({ request }) => {
      const q = new URL(request.url).searchParams
      return (
        authorize(request, accountRoles) ??
        access(q.get('farm_id') ?? '', q.get('base_digest') ?? '')
      )
    }),
    http.post(route, ({ request }) =>
      once(request, async () => {
        const body = (await request.json()) as {
          farm_id: string
          base_digest: string
          revision: number
          groups: Groups
        }
        if (!body || request.signal.aborted) return failure('请求无效或已取消。')
        const save = () => authorize(request) ?? access(body.farm_id, body.base_digest, body)
        // 同源标签页共享本地草稿，读取版本和落盘需要串行执行。
        return globalThis.navigator?.locks
          ? navigator.locks.request('windhub.energy-draft', { signal: request.signal }, save)
          : save()
      }),
    ),
  ]
}
