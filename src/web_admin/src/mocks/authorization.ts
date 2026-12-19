import { HttpResponse } from 'msw'
import { previewUserId, useAccountPreview } from '../stores/accountPreview'

let token = crypto.randomUUID()
export function sessionHeaders(rotate = false) {
  if (rotate) {
    token = crypto.randomUUID()
    receipts.clear()
  }
  return { 'X-CSRF-Token': token, 'Cache-Control': 'no-store' }
}
export function failure(message: string, status = 400, code = 'INVALID_REQUEST') {
  return HttpResponse.json({ message, code, trace_id: crypto.randomUUID() }, { status })
}
export function authorize(request: Request, roles: readonly string[] = ['管理员', '运维人员']) {
  const user = useAccountPreview().current
  if (!user?.enabled) return failure('请登录。', 401, 'UNAUTHENTICATED')
  if (!roles.includes(user.role)) return failure('没有操作权限。', 403, 'FORBIDDEN')
  if (user.id !== previewUserId) {
    const query = new URL(request.url).searchParams
    const farm = query.get('farm_id') || query.get('farm')
    if ((roles.length === 1 && roles[0] === '管理员') || (farm && !user.farm_ids?.includes(farm)))
      return failure('没有操作权限。', 403, 'FORBIDDEN')
  }
  if (request.method !== 'GET') {
    if (request.headers.get('X-CSRF-Token') !== token) return failure('会话已变更。', 403, 'CSRF')
    if (!request.headers.get('Idempotency-Key')?.trim()) return failure('缺少操作标识。')
  }
}
const receipts = new Map<string, { fingerprint: string; response: Promise<Response> }>()
function canonical(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(canonical)
  if (value && typeof value === 'object')
    return Object.fromEntries(
      Object.entries(value)
        .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
        .map(([k, v]) => [k, canonical(v)]),
    )
  return value
}
// 并发重复提交共享同一执行结果。只保存载荷指纹，避免缓存口令。
export async function once(
  request: Request,
  run: () => Promise<Response>,
  roles?: readonly string[],
) {
  const denied = authorize(request, roles)
  if (denied) return denied
  const epoch = token
  const key = request.headers.get('Idempotency-Key')!
  const binary = request.headers.get('content-type') === 'application/vnd.sqlite3'
  const body = binary ? '' : await request.clone().text()
  let payload: unknown
  try {
    payload = binary
      ? {
          sha256: Array.from(
            new Uint8Array(
              await crypto.subtle.digest('SHA-256', await request.clone().arrayBuffer()),
            ),
          ),
        }
      : body
        ? JSON.parse(body)
        : null
  } catch {
    return failure('无效的 JSON。')
  }
  const bytes = new TextEncoder().encode(
    JSON.stringify([
      request.method,
      request.url,
      request.headers.get('Content-Type'),
      request.headers.get('If-Match'),
      canonical(payload),
    ]),
  )
  const fingerprint = String(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))
  if (epoch !== token) return failure('会话已变更。', 403, 'CSRF')
  const prior = receipts.get(key)
  if (prior)
    return prior.fingerprint === fingerprint
      ? (await prior.response).clone()
      : failure('操作标识已用于其他请求。', 409, 'CONFLICT')
  const response = run()
  receipts.set(key, { fingerprint, response })
  return (await response).clone()
}
