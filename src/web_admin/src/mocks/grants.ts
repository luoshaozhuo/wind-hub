import { http, HttpResponse } from 'msw'
import { accountRoles } from '../domain/admin'
import { useAccountPreview } from '../stores/accountPreview'
import { workingDatabase } from '../native-config/store'
import { authorize, failure, once, sessionHeaders } from './authorization'
import { paginate } from './pagination'

const root = '*/api/v1/'
const roles = accountRoles.map((name, index) => ({
  name,
  id: ['admin', 'operator', 'viewer'][index],
}))
const checks = new Map<string, { signature: string; expires: number }>()
type Grant = { version: number; role_ids: string[]; farm_ids: string[]; confirmation_id?: string }
type Change = { id: string; action: 'users.roles' | 'users.disable'; payload: Grant }
async function change(request: Request, preview: boolean, id?: string, disable = false) {
  const body = (await request.json()) as Change & Grant
  const action = preview ? body.action : disable ? 'users.disable' : 'users.roles'
  const target = preview ? body.id : id
  const input = preview ? body.payload : body
  const account = useAccountPreview()
  const user = account.users.find((u) => u.id === target)
  if (!user) return failure('账号已不存在。', 404)
  if (user.id === account.current?.id) return failure('禁止修改本人权限或停用本人。', 403)
  if (!input || !Number.isInteger(input.version) || input.version !== (user.version ?? 1))
    return failure('账号版本已变化。', 409)
  const isRole = action === 'users.roles'
  const fields = isRole ? ['version', 'role_ids', 'farm_ids'] : ['version', 'enabled']
  if (!preview) fields.push('confirmation_id')
  if (Object.keys(input).some((k) => !fields.includes(k))) return failure('变更字段无效。')
  const role = roles.find((r) => r.id === input.role_ids?.[0])
  const farms = workingDatabase.value?.farms ?? []
  if (
    isRole &&
    (!role ||
      !Array.isArray(input.role_ids) ||
      input.role_ids.length !== 1 ||
      !Array.isArray(input.farm_ids) ||
      input.farm_ids.length !== new Set(input.farm_ids).size ||
      input.farm_ids.some((k) => !farms.some((f) => f.id === k)))
  )
    return failure('角色或风场范围无效。')
  if (!isRole && (!user.enabled || !('enabled' in input) || input.enabled !== false))
    return failure('账号状态已变化。', 409)
  const farm_ids = isRole ? [...input.farm_ids].sort() : []
  const signature = JSON.stringify([
    sessionHeaders()['X-CSRF-Token'],
    action,
    user.id,
    input.version,
    role?.id,
    farm_ids,
    workingDatabase.value?.hash,
  ])
  const now = Date.now()
  if (preview) {
    for (const [key, check] of checks) if (check.expires <= now) checks.delete(key)
    const confirmation_id = crypto.randomUUID()
    checks.set(confirmation_id, { signature, expires: now + 60000 })
    return HttpResponse.json({
      confirmation_id,
      expires_at: new Date(now + 60000).toISOString(),
      targets: [user.id],
      count: 1,
      version: input.version,
      farm_ids,
      diff: isRole
        ? { role: [user.role, role!.name], farms: [user.farm_ids ?? [], farm_ids] }
        : { enabled: [true, false] },
    })
  }
  const check = checks.get(input.confirmation_id ?? '')
  if (!check || check.signature !== signature || check.expires <= now)
    return failure('核对单已失效。', 409)
  checks.delete(input.confirmation_id!)
  const updated = account.changeAccess(
    user.id,
    isRole ? { role: role!.name, farm_ids } : { enabled: false },
  )
  return HttpResponse.json({ user: updated, revoked: true })
}
export const grantHandlers = [
  http.get(
    root + 'roles',
    ({ request }) => authorize(request, ['管理员']) ?? paginate(request, roles),
  ),
  http.post(root + 'confirmations', async ({ request }) => {
    const body = (await request.clone().json()) as Change
    if (!['users.roles', 'users.disable'].includes(body?.action)) return
    return once(request, () => change(request, true), ['管理员'])
  }),
  http.put(root + 'users/:id/roles', ({ request, params }) =>
    once(request, () => change(request, false, String(params.id)), ['管理员']),
  ),
  http.patch(root + 'users/:id', async ({ request, params }) => {
    if (((await request.clone().json()) as { enabled?: boolean })?.enabled !== false) return
    return once(request, () => change(request, false, String(params.id), true), ['管理员'])
  }),
]
