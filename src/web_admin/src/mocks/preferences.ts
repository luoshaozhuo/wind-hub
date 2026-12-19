import { http, HttpResponse } from 'msw'
import { accountRoles } from '../domain/admin'
import { projectFarms } from '../native-config/store'
import { previewUserId, useAccountPreview } from '../stores/accountPreview'
import type { Preferences } from '../stores/session'
import { failure, once } from './authorization'

const root = '*/api/v1/sessions/current/'
const key = (id: string) => 'windhub.mock.preferences.' + encodeURIComponent(id)
export function preferences(id?: string): Preferences {
  if (!id) return {}
  try {
    const value = JSON.parse(localStorage.getItem(key(id)) ?? '{}')
    return {
      farm_id: typeof value.farm_id === 'string' ? value.farm_id : undefined,
      theme: value.theme === 'dark' || value.theme === 'light' ? value.theme : undefined,
      language: value.language,
      layout: value.layout,
    }
  } catch {
    return {}
  }
}
async function update(request: Request, farm: boolean) {
  const user = useAccountPreview().current!
  const body = (await request.json()) as Preferences
  if (!body || typeof body !== 'object' || Array.isArray(body) || !Object.keys(body).length)
    return failure('偏好内容无效。')
  const next = preferences(user.id)
  if (farm) {
    if (
      Object.keys(body).length !== 1 ||
      (typeof body.farm_id !== 'string' && body.farm_id !== null) ||
      body.farm_id === ''
    )
      return failure('请选择风场或清空偏好。')
    const id = body.farm_id
    if (
      id &&
      (!projectFarms.value.some((f) => f.id === id) ||
        (user.id !== previewUserId && !user.farm_ids?.includes(id)))
    )
      return failure('风场不存在或无权选择。', 403, 'FORBIDDEN')
    next.farm_id = id
  } else {
    if (
      Object.keys(body).some((k) => !['theme', 'language', 'layout'].includes(k)) ||
      (body.theme !== undefined && !['dark', 'light'].includes(body.theme)) ||
      (body.language !== undefined &&
        (typeof body.language !== 'string' ||
          !/^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$/.test(body.language))) ||
      (body.layout !== undefined && ![0, 1, 2, 3, 4].includes(body.layout))
    )
      return failure('仅允许更新有效的显示偏好。')
    Object.assign(next, body)
  }
  try {
    localStorage.setItem(key(user.id), JSON.stringify(next))
  } catch {
    return failure('无法保存演示偏好。', 503, 'UNAVAILABLE')
  }
  return HttpResponse.json(next)
}
export const preferenceHandlers = [
  http.put(root + 'farm', ({ request }) =>
    once(request, () => update(request, true), accountRoles),
  ),
  http.patch(root + 'preferences', ({ request }) =>
    once(request, () => update(request, false), accountRoles),
  ),
]
