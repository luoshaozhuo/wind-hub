// 预览接口只供 MSW 和单元测试使用。真实服务统一由 resource 请求。
import createClient from 'openapi-fetch'
import type { paths } from '../mocks/preview'

// 生成路径已含 /api/v1 前缀；VITE_API_BASE 允许指向其他主机（可含 /api/v1 后缀，
// 这里剥掉以避免重复）。
export const API_BASE = (import.meta.env.VITE_API_BASE || '')
  .replace(/\/api\/v1\/?$/, '')
  .replace(/\/$/, '')

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code = 'HTTP_ERROR',
    public readonly details: Record<string, unknown> = {},
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

interface ErrorEnvelope {
  error?: {
    code?: string
    message?: string
    details?: Record<string, unknown>
  }
  detail?: unknown
}

/** 把任意捕获值归一化为 ApiError；已是 ApiError 时原样返回。 */
export function normalizeApiError(error: unknown, status = 0): ApiError {
  if (error instanceof ApiError) return error
  if (error && typeof error === 'object') {
    if (!(error instanceof Error) && 'message' in error && typeof error.message === 'string') {
      const { message, code, ...details } = error as Record<string, unknown>
      return new ApiError(String(message), status, String(code ?? 'HTTP_ERROR'), details)
    }
    const body = error as ErrorEnvelope
    const envelope = body.error
    if (envelope && typeof envelope === 'object') {
      return new ApiError(
        String(envelope.message || 'Request failed'),
        status,
        String(envelope.code || 'HTTP_ERROR'),
        envelope.details && typeof envelope.details === 'object' ? envelope.details : {},
      )
    }
    // FastAPI 默认 detail 兜底（非统一包络的框架级错误）。
    const detail = body.detail
    if (detail && typeof detail === 'object') {
      const value = detail as Record<string, unknown>
      return new ApiError(
        String(value.message || 'Request failed'),
        status,
        String(value.code || 'HTTP_ERROR'),
        value.details && typeof value.details === 'object'
          ? (value.details as Record<string, unknown>)
          : {},
      )
    }
    if (detail !== undefined) return new ApiError(String(detail), status)
  }
  if (error instanceof Error) return new ApiError(error.message, status, 'NETWORK_ERROR')
  return new ApiError(String(error || 'Request failed'), status)
}

function assertPreview() {
  if (!import.meta.env.TEST && import.meta.env.VITE_API_MODE !== 'mock')
    throw new ApiError('该操作仅在模拟预览中可用', 403)
}
export const client = createClient<paths>({
  baseUrl: API_BASE,
  // 调用时解析当前 globalThis.fetch：MSW（测试 Node 拦截器）在模块加载后
  // 替换全局 fetch，捕获旧引用会绕过拦截。
  fetch: (...args) => {
    assertPreview()
    return globalThis.fetch(...args)
  },
  // openapi-fetch 默认在抛出前保留 fetch TypeError；统一在 call() 归一化。
})

// openapi-fetch 返回 { data?, error?, response }（非判别联合）；data 缺失即错误路径。
interface FetchResult<T> {
  data?: T | undefined
  error?: unknown
  response: Response
}

/** 执行一次 openapi-fetch 调用：错误包络/网络异常统一抛 ApiError。 */
export async function call<T>(result: Promise<FetchResult<T>>): Promise<T> {
  let resolved: FetchResult<T>
  try {
    resolved = await result
  } catch (error) {
    // fetch 网络层失败（连接拒绝、DNS、CORS）：HTTP 状态不可用，记 0。
    throw normalizeApiError(error, 0)
  }
  if (resolved.error !== undefined || resolved.data === undefined) {
    throw normalizeApiError(resolved.error, resolved.response.status)
  }
  return resolved.data
}

/** 二进制下载（配置备份等非 JSON 响应）。 */
export async function downloadBlob(path: string): Promise<Blob> {
  assertPreview()
  let response: Response
  try {
    response = await fetch(API_BASE + path)
  } catch (error) {
    throw normalizeApiError(error, 0)
  }
  if (!response.ok) {
    let body: unknown = null
    try {
      body = await response.json()
    } catch {
      // 非 JSON 上游/代理错误仍保留 HTTP 状态。
    }
    throw normalizeApiError(body ?? response.statusText, response.status)
  }
  return await response.blob()
}
