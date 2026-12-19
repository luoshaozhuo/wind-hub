import type { paths } from './generated/schema'
type Route<S extends string> = S extends `${infer Start}{${string}}${infer End}`
  ? `${Start}${string}${Route<End>}`
  : S
type ApiPath<S> = S extends `/api/v1/${infer Path}` ? Route<Path> : never
export type ResourcePath = ApiPath<keyof paths>
import { API_BASE, ApiError, normalizeApiError } from './client'

// 仅保存在内存，登录和会话恢复时由服务端响应头提供。
let csrf = ''
export function writeHeaders(operation = crypto.randomUUID() as string) {
  if (!csrf) throw new ApiError('缺少会话防伪凭据，请重新登录。', 401)
  return { 'X-CSRF-Token': csrf, 'Idempotency-Key': operation }
}
type Method = 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
export async function resource<T>(
  path: ResourcePath | `${ResourcePath}?${string}`,
  body?: unknown,
  signal?: AbortSignal,
  method: Method = body === undefined ? 'GET' : 'POST',
  operation?: string,
): Promise<T> {
  const timeout = AbortSignal.timeout(15000)
  const login = path === 'sessions' && method === 'POST'
  const restore = path === 'sessions/current' && method === 'GET'
  const response = await fetch(API_BASE + '/api/v1/' + path, {
    method,
    cache: 'no-store',
    credentials: 'include',
    redirect: 'error',
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    headers: {
      ...(method === 'GET' || login ? {} : writeHeaders(operation)),
      ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
    },
    body: JSON.stringify(body),
  })
  const result = await response.json().catch(() => null)
  if (!response.ok) throw normalizeApiError(result, response.status)
  if (result == null) throw new ApiError('未收到有效数据，请重试。', response.status)
  if (login || restore) csrf = response.headers.get('X-CSRF-Token') ?? ''
  if (path === 'sessions/current' && method === 'DELETE') csrf = ''
  return result
}
