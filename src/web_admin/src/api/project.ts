import { resource, writeHeaders } from './resource'
import { API_BASE, normalizeApiError } from './client'
export type StagedImport = {
  import_id: string
  base_digest: string
  candidate_digest: string
  size_bytes: number
  schema_version: string
  expires_at: string
  added: string[]
  removed: string[]
  retained: string[]
}
export type RollbackSource = { farm_id: string; publication_id: string; rollback_digest: string }
export async function stageDatabase(base_digest: string, source: File | string | RollbackSource) {
  let staged: StagedImport
  if (typeof source === 'object' && 'publication_id' in source) {
    staged = await resource<StagedImport>('project/imports', {
      base_digest,
      source: 'rollback',
      farm_id: source.farm_id,
      publication_id: source.publication_id,
    })
    if (!source.rollback_digest || staged.candidate_digest !== source.rollback_digest)
      throw Error('发布前备份摘要不一致。')
  } else if (typeof source === 'string') {
    staged = await resource<StagedImport>('project/imports', {
      base_digest,
      source: 'configuration',
      farm_id: source,
    })
  } else {
    if (!source.size || source.size > 16 * 1024 * 1024)
      throw Error('请选择不超过 16 MiB 的 SQLite 配置库。')
    const bytes = await source.arrayBuffer()
    const response = await fetch(
      API_BASE + '/api/project/imports?' + new URLSearchParams({ base_digest }),
      {
        method: 'POST',
        credentials: 'include',
        redirect: 'error',
        headers: { ...writeHeaders(), 'Content-Type': 'application/vnd.sqlite3' },
        body: bytes,
        signal: AbortSignal.timeout(30000),
      },
    )
    const body = await response.json().catch(() => null)
    if (!response.ok) throw normalizeApiError(body, response.status)
    const digest = await crypto.subtle.digest('SHA-256', bytes)
    if (
      body?.size_bytes !== bytes.byteLength ||
      body.candidate_digest !==
        Array.from(new Uint8Array(digest), (v) => v.toString(16).padStart(2, '0')).join('')
    )
      throw Error('暂存库摘要或大小不一致。')
    staged = body
  }
  if (
    staged.base_digest !== base_digest ||
    !staged.import_id ||
    !staged.candidate_digest ||
    !(Date.parse(staged.expires_at) > Date.now())
  )
    throw Error('工作库基准已变化或暂存已过期。')
  return staged
}
export async function checkImport(stage: StagedImport) {
  const { import_id, base_digest, candidate_digest } = stage
  const payload = { import_id, base_digest, candidate_digest }
  const check = await resource<typeof payload & { confirmation_id: string; expires_at: string }>(
    'confirmations',
    { action: 'project.import', payload },
  )
  if (
    !check.confirmation_id ||
    check.import_id !== import_id ||
    check.base_digest !== base_digest ||
    check.candidate_digest !== candidate_digest ||
    !(Date.parse(check.expires_at) > Date.now())
  )
    throw Error('导入核对单无效。')
  return { ...payload, confirmation_id: check.confirmation_id }
}
export async function backupDatabase(expected?: string) {
  const response = await fetch(API_BASE + '/api/project/backup', {
    cache: 'no-store',
    credentials: 'include',
    redirect: 'error',
    headers: expected ? { 'If-Match': '"' + expected + '"' } : {},
    signal: AbortSignal.timeout(30000),
  })
  if (!response.ok)
    throw normalizeApiError(await response.json().catch(() => null), response.status)
  const bytes = new Uint8Array(await response.arrayBuffer())
  const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (v) =>
    v.toString(16).padStart(2, '0'),
  ).join('')
  if ((expected && expected !== digest) || response.headers.get('ETag') !== '"' + digest + '"')
    throw Error('备份文件与工作库版本不一致。')
  return bytes
}
