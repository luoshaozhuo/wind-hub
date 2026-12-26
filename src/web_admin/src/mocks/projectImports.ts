import { http, HttpResponse } from 'msw'
import { failure, once, sessionHeaders } from './authorization'
import type { StagedImport } from '../api/project'
import { validateForExport, type Snapshot } from '../native-config/database'
import { decodeWorkingFile } from '../native-config/store'
import { serviceVersion } from './databaseVersions'
import { setRegistry } from './registry'

type Entry = { stage: StagedImport; file: Snapshot; owner: string; confirmation?: string }
const root = '*/api/'
const admin = ['管理员']
const owner = () => sessionHeaders()['X-CSRF-Token']
export const rollbackFiles = new Map<string, { current: string; hash: string; bytes: string }>()
export function projectImports(
  current: () => Promise<{ version?: string; hash: string; farms?: { id: string }[] }>,
  replace: (file: Snapshot, expected: string) => Promise<void>,
  online: (id: string) => boolean,
) {
  const entries = new Map<string, Entry>()
  function expire() {
    for (const [key, e] of entries)
      if (e.owner !== owner() || Date.parse(e.stage.expires_at) <= Date.now()) entries.delete(key)
  }
  async function stage(request: Request) {
    const user = owner()
    const before = await current()
    let bytes: Uint8Array<ArrayBuffer>
    if (request.headers.get('content-type') === 'application/vnd.sqlite3') {
      const q = new URL(request.url).searchParams
      if (q.get('base_digest') !== before.hash) return failure('工作库已变化。', 409, 'CONFLICT')
      if (q.size !== 1) return failure('上传不能同时指定其他来源。')
      bytes = new Uint8Array(await request.arrayBuffer())
    } else {
      const input = (await request.json()) as {
        farm_id: string
        base_digest: string
        source: string
        publication_id?: string
      }
      if (
        !['configuration', 'rollback'].includes(input?.source) ||
        Object.keys(input).length !== (input.source === 'rollback' ? 4 : 3) ||
        !input.farm_id ||
        new URL(request.url).search
      )
        return failure('请选择已登记的配置服务。')
      if (input.base_digest !== before.hash) return failure('工作库已变化。', 409, 'CONFLICT')
      if (!before.farms?.some((f) => f.id === input.farm_id) || !online(input.farm_id))
        return failure('配置服务不可用。', 409)
      const version = serviceVersion(input.farm_id)
      if (!version) return failure('没有已确认版本。', 404)
      const previous = rollbackFiles.get(input.farm_id)
      if (
        input.source === 'rollback' &&
        (!previous ||
          previous.current !== version.id ||
          input.publication_id !== version.id ||
          before.hash !== version.id)
      )
        return failure('发布记录已变化。', 409)
      bytes = Uint8Array.from(
        atob(input.source === 'rollback' ? previous!.bytes : version.database.bytes),
        (c) => c.charCodeAt(0),
      )
    }
    if (
      bytes.length > 16 * 1024 * 1024 ||
      new TextDecoder().decode(bytes.subarray(0, 16)) !== 'SQLite format 3\0'
    )
      return failure('请选择有效的 SQLite 单文件。')
    const file = await decodeWorkingFile(bytes, '')
    if (typeof file.bytes === 'string' || !file.farms) return failure('不支持该配置库结构。')
    if (before.version === 'wind-hub' && file.version !== 'wind-hub')
      return failure('不能用旧版配置库覆盖 原生工作库。')
    await validateForExport(file as Snapshot)
    if (user !== owner() || before.hash !== (await current()).hash)
      return failure('会话或工作库已变化。', 409)
    const from = new Set(before.farms?.map((f) => f.id)),
      to = new Set(file.farms.map((f) => f.id))
    const stage: StagedImport = {
      import_id: crypto.randomUUID(),
      base_digest: before.hash,
      candidate_digest: file.hash,
      size_bytes: bytes.length,
      schema_version: file.version,
      expires_at: new Date(Date.now() + 300000).toISOString(),
      added: [...to].filter((id) => !from.has(id)),
      removed: [...from].filter((id) => !to.has(id)),
      retained: [...from].filter((id) => to.has(id)),
    }
    expire()
    if (entries.size >= 4) entries.delete(entries.keys().next().value!)
    entries.set(stage.import_id, { stage, file: file as Snapshot, owner: user })
    return HttpResponse.json(stage, { status: 201 })
  }
  type Binding = Pick<StagedImport, 'import_id' | 'base_digest' | 'candidate_digest'> & {
    confirmation_id?: string
  }
  async function commit(request: Request, preview: boolean) {
    const raw = (await request.json()) as Binding & { payload: Binding }
    const input = preview ? raw.payload : raw
    expire()
    const entry = entries.get(input?.import_id)
    if (
      !entry ||
      entry.owner !== owner() ||
      entry.stage.base_digest !== input.base_digest ||
      entry.stage.candidate_digest !== input.candidate_digest ||
      Object.keys(input).length !== (preview ? 3 : 4) ||
      input.base_digest !== (await current()).hash
    )
      return failure('暂存已过期或工作库已变化。', 409, 'CONFLICT')
    if (preview) {
      entry.confirmation = crypto.randomUUID()
      return HttpResponse.json({
        ...input,
        confirmation_id: entry.confirmation,
        expires_at: entry.stage.expires_at,
        targets: [...entry.stage.removed, ...entry.stage.retained, ...entry.stage.added],
      })
    }
    if (
      !entry.confirmation ||
      input.confirmation_id !== entry.confirmation ||
      entry.owner !== owner()
    )
      return failure('替换核对单不可用。', 409, 'CONFLICT')
    entries.delete(input.import_id)
    await replace(entry.file, input.base_digest)
    setRegistry(entry.file.inventory)
    return HttpResponse.json({ base_digest: entry.file.hash })
  }
  const guarded = (request: Request, run: () => Promise<Response>) =>
    once(
      request,
      async () => {
        try {
          return await run()
        } catch (e) {
          return failure(e instanceof Error ? e.message : '配置库处理失败。', 409, 'CONFLICT')
        }
      },
      admin,
    )
  return [
    http.post(root + 'project/recovery', ({ request }) =>
      guarded(request, async () => failure('工作库故障状态已变化。', 409, 'CONFLICT')),
    ),
    http.post(root + 'project/imports', ({ request }) => guarded(request, () => stage(request))),
    http.post(root + 'confirmations', async ({ request }) => {
      const { action } = (await request.clone().json()) as { action: string }
      if (action === 'project.recovery')
        return guarded(request, async () => failure('工作库故障状态已变化。', 409, 'CONFLICT'))
      if (action !== 'project.import') return
      return guarded(request, () => commit(request, true))
    }),
    http.post(root + 'project/import', ({ request }) =>
      guarded(request, () => commit(request, false)),
    ),
  ]
}
