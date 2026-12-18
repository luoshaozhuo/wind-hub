import { API_BASE, ApiError, normalizeApiError } from './client'

// Web App resources awaiting publication in the server OpenAPI schema.
export async function resource<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const timeout = AbortSignal.timeout(15000)
  const response = await fetch(API_BASE + '/api/v1/' + path, {
    cache: 'no-store',
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    ...(body === undefined
      ? {}
      : {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        }),
  })
  const result = await response.json().catch(() => null)
  if (!response.ok) throw normalizeApiError(result, response.status)
  if (result == null) throw new ApiError('未收到有效数据，请重试。', response.status)
  return result
}
