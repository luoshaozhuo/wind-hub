import { API_BASE, ApiError } from './client'
import type { DataPathPatch, DataPathSnapshot } from '../domain/dataPath'
import type { ConfigurationSnapshot, ConfigUpdateResult } from '../domain/projectConfig'

async function request(siteId: string, operation: string, options: RequestInit = {}) {
  const response = await fetch(
    API_BASE + '/api/v1/project-config/' + encodeURIComponent(siteId) + '/' + operation,
    { ...options, signal: options.signal ?? AbortSignal.timeout(8000) },
  )
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new ApiError(body.error?.message ?? '配置服务请求失败。', response.status)
  }
  return response
}

export const projectConfigApi = {
  async dataPath(siteId: string, signal: AbortSignal): Promise<DataPathSnapshot> {
    return (
      await request(siteId, 'data-path', {
        signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
      })
    ).json()
  },
  async applyDataPath(
    siteId: string,
    hash: string,
    changes: DataPathPatch[],
  ): Promise<DataPathSnapshot> {
    return (
      await request(siteId, 'data-path', {
        method: 'POST',
        headers: { 'If-Match': '"' + hash + '"', 'Content-Type': 'application/json' },
        body: JSON.stringify({ changes }),
      })
    ).json()
  },
  async status(siteId: string, signal: AbortSignal): Promise<ConfigurationSnapshot> {
    return (
      await request(siteId, 'status', {
        signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
      })
    ).json()
  },
  async backup(siteId: string, hash: string): Promise<Blob> {
    return (await request(siteId, 'backup', { headers: { 'If-Match': '"' + hash + '"' } })).blob()
  },
  async upload(siteId: string, hash: string, file: File): Promise<void> {
    await request(siteId, 'restore', {
      method: 'POST',
      headers: { 'If-Match': '"' + hash + '"', 'Content-Type': 'application/octet-stream' },
      body: file,
    })
  },
  async notify(siteId: string, hash: string): Promise<ConfigUpdateResult[]> {
    return (
      await request(siteId, 'notify', { method: 'POST', headers: { 'If-Match': '"' + hash + '"' } })
    ).json()
  },
}
