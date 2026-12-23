import { activeTask } from './taskRuntime'
import { policyHandlers, changePolicies, policyTables } from './policies'
import { rowHandlers } from './projectRows'
import { preferenceHandlers, preferences } from './preferences'
import { accountRoles } from '../domain/admin'
import { grantHandlers } from './grants'
import { setRegistry } from './registry'
import type { AdminUser } from '../domain/admin'
import { http, HttpResponse } from 'msw'
import { authorize, failure, once, sessionHeaders } from './authorization'
import { paginate } from './pagination'
import { previewUserId, useAccountPreview } from '../stores/accountPreview'
import { auditHandlers } from './audit'
import type { SessionInfo } from '../stores/session'
import { type FarmCreation } from '../native-config/store'
import { validFarmId } from '../domain/projectConfig'
import {
  appendFarm,
  applyProjectChanges,
  previewDatabase,
  type Snapshot,
} from '../native-config/database'
import { loadStartupDatabase } from '../native-config/startupDatabase'
import { bytesOf, type FarmDraft } from '../native-config/configDraft'
function session(rotate = false) {
  const account = useAccountPreview()
  const result: SessionInfo = {
    preferences: preferences(account.current?.id),
    current: account.current ? { ...account.current, version: account.current.version ?? 1 } : null,
    passwordRequired: account.passwordRequired,
    label: 'MOCK 预览',
    notice: '独立演示数据，未连接现场设备',
    help: {
      vendor: 'wind-hub（演示）',
      license: 'MOCK-WIND-HUB',
      note: '演示授权 ID 不是正式授权。',
    },
  }
  return HttpResponse.json(result, { headers: sessionHeaders(rotate) })
}
function fail(error: unknown, status = 400) {
  return failure(
    error instanceof Error ? error.message : '操作失败。',
    status,
    status === 409 ? 'CONFLICT' : 'INVALID_REQUEST',
  )
}
const api = '*/api/v1'
const root = api + '/admin'
export const adminResources = [
  ...policyHandlers(currentFile, write),
  ...rowHandlers(currentFile),
  ...auditHandlers,
  ...grantHandlers,
  ...preferenceHandlers,
  http.get(api + '/sessions/current', () => session()),
  http.post(api + '/sessions', async ({ request }) => {
    try {
      const origin = request.headers.get('Origin')
      if (origin && origin !== new URL(request.url).origin) return failure('登录来源无效。', 403)
      const body = (await request.json()) as Record<string, unknown>
      if (
        Object.keys(body).some((k) => !['id', 'password'].includes(k)) ||
        typeof body.password !== 'string' ||
        (body.id !== previewUserId && body.id !== '')
      )
        return failure('演示账号为 mock-admin。', 401)
      await useAccountPreview().signIn(body.password)
      return session(true)
    } catch (e) {
      return fail(e, 401)
    }
  }),
  http.delete(api + '/sessions/current', ({ request }) => {
    const denied = authorize(request, accountRoles)
    if (denied) return denied
    useAccountPreview().signOut()
    return session(true)
  }),
  http.get(
    api + '/users',
    ({ request }) =>
      authorize(request, ['管理员']) ??
      paginate(
        request,
        useAccountPreview().users.map((u) => ({
          ...u,
          version: u.version ?? 1,
          farm_ids: u.farm_ids ?? [],
        })),
      ),
  ),
  http.post(api + '/users', ({ request }) => once(request, () => saveAccount(request), ['管理员'])),
  http.patch(api + '/users/:id', ({ request, params }) =>
    once(request, () => saveAccount(request, String(params.id)), ['管理员']),
  ),
  http.get(api + '/project', async ({ request }) => {
    const denied = authorize(request, accountRoles)
    if (denied) return denied
    const file = await currentFile()
    const user = useAccountPreview().current!
    const can_backup = user.id === previewUserId && user.role === '管理员'
    return HttpResponse.json({
      can_backup,
      base_digest: file.hash,
      schema_version: file.version,
      farms: (file.farms ?? []).filter((f) => can_backup || user.farm_ids?.includes(f.id)),
    })
  }),
  http.get(api + '/project/backup', async ({ request }) => {
    const denied = authorize(request, ['管理员'])
    if (denied) return denied
    try {
      const file = await currentFile()
      const tag = '"' + file.hash + '"'
      if (request.headers.has('If-Match') && request.headers.get('If-Match') !== tag)
        return failure('工作库已变化，请刷新。', 412, 'CONFLICT')
      setRegistry('inventory' in file ? file.inventory : undefined)
      return new HttpResponse(binary(file), {
        headers: {
          ETag: tag,
          'Content-Type': 'application/vnd.sqlite3',
          'Cache-Control': 'no-store',
        },
      })
    } catch (e) {
      return fail(e, 500)
    }
  }),
  http.post(root + '/farms', ({ request }) =>
    once(request, async () => {
      try {
        const file = await currentFile()
        if (typeof file.bytes === 'string') throw Error('新建风场需要 2.1.0 或 2.3.0 工作库。')
        if (request.headers.get('If-Match') !== '"' + file.hash + '"')
          throw new Conflict('工作库已变化，请核对后重试。')
        const body = (await request.json()) as FarmCreation
        if (Object.keys(body).some((k) => !['id', 'name', 'source', 'basis'].includes(k)))
          return failure('未知风场字段。')
        const { id, name, source, basis } = body
        if (file.farms?.some((f) => f.id === id))
          return failure('风场编号已经存在。', 409, 'CONFLICT')
        if (
          typeof id !== 'string' ||
          !validFarmId(id) ||
          typeof name !== 'string' ||
          !name.trim() ||
          name.length > 80 ||
          typeof source !== 'string' ||
          (basis === 'current' ? !source : basis !== 'blank' || source !== '')
        )
          throw Error('风场信息或新建方式无效。')
        const next = await appendFarm(file as Snapshot, source, id, name.trim(), basis)
        await write(next, file.hash)
        setRegistry(next.inventory)
        return new HttpResponse(next.bytes, {
          status: 201,
          headers: {
            ETag: '"' + next.hash + '"',
            'Content-Type': 'application/vnd.sqlite3',
            'Cache-Control': 'no-store',
          },
        })
      } catch (e) {
        return fail(e, e instanceof Conflict ? 409 : 400)
      }
    }, ['管理员']),
  ),
  http.post(api + '/project/changes', ({ request }) =>
    once(request, async () => {
      try {
        const body = (await request.json()) as {
          base_digest: string
          farm_id?: string
          changes: import('../native-config/database').ProjectChange[]
        }
        const file = await currentFile()
        if (
          !body?.base_digest ||
          Object.keys(body).some((k) => !['base_digest', 'changes', 'farm_id'].includes(k))
        )
          return failure('请提供工作库基准及资源变更。')
        if (file.hash !== body.base_digest) return failure('工作库已变化。', 409, 'CONFLICT')
        if (typeof file.bytes === 'string') return failure('无法编辑非正式结构。')
        if (body.changes.some((c) => c.action !== 'create' && activeTask(c.kind, c.key.id)))
          return failure('请先确认任务已停止。', 409, 'CONFLICT')
        const next = body.changes.some((c) => policyTables.has(c.kind))
          ? await changePolicies(
              file as Snapshot,
              body.farm_id ?? '',
              body.changes as unknown as Parameters<typeof changePolicies>[2],
            )
          : Object.assign(await applyProjectChanges(file as Snapshot, body.changes), {
              reviews: 'reviews' in file ? file.reviews : undefined,
            })
        const denied = authorize(request, ['管理员'])
        if (denied) return denied
        await write(next, file.hash)
        setRegistry(next.inventory)
        return HttpResponse.json({
          base_digest: next.hash,
          affected: body.changes.map(({ kind, key }) => ({ kind, key })),
        })
      } catch (e) {
        return fail(e, e instanceof Conflict ? 409 : 400)
      }
    }, ['管理员']),
  ),
]
class Conflict extends Error {}
type WorkingFile = Snapshot | FarmDraft
const binary = (file: WorkingFile) =>
  typeof file.bytes === 'string' ? bytesOf(file as FarmDraft) : file.bytes
// 独立演示工作区只读取自己的草稿，避免覆盖用户原有的预览配置。
const demoWorkspace = import.meta.env.MODE === 'mock' && import.meta.env.VITE_DEMO_WORKSPACE === '1'
function previousDatabase(): FarmDraft | undefined {
  try {
    return JSON.parse(localStorage.getItem('wind-hub.mock.open-database.v1') ?? 'null') ?? undefined
  } catch {
    return undefined
  }
}
export async function currentFile(): Promise<WorkingFile> {
  const db = await getStore()
  const read = db.transaction('files').objectStore('files').get('current')
  const existing = await new Promise<WorkingFile | undefined>((resolve, reject) => {
    read.onsuccess = () => resolve(read.result)
    read.onerror = () => reject(read.error)
  })
  if (existing) return existing
  const previous = demoWorkspace ? undefined : previousDatabase()
  const seed = previous ? undefined : await loadStartupDatabase(() => false)
  const file =
    previous ??
    (seed &&
      (demoWorkspace
        ? await (await import('./evaluationDemo')).withEvaluation(seed)
        : await previewDatabase(seed)))
  if (!file) throw Error('无法初始化工作库。')
  try {
    await write(file, undefined)
  } catch (e) {
    if (e instanceof Conflict) return await currentFile()
    throw e
  }
  return file
}
let dbOpening: Promise<IDBDatabase> | undefined

function getStore() {
  return (dbOpening ??= new Promise<IDBDatabase>((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(Error('浏览器不支持原生草稿存储。'))
      return
    }
    const req = indexedDB.open(
      demoWorkspace ? 'windhub-demo-ee-config-2.4' : 'windhub-native-config-v1',
      1,
    )
    req.onupgradeneeded = () => req.result.createObjectStore('files')
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  }).catch((e) => {
    dbOpening = undefined
    throw e
  }))
}
export async function write(file: WorkingFile, expected: string | undefined) {
  const db = await getStore()
  let conflict = false
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction('files', 'readwrite')
    const store = tx.objectStore('files')
    const read = store.get('current')
    read.onsuccess = () => {
      if ((read.result as Snapshot | undefined)?.hash !== expected) {
        conflict = true
        tx.abort()
        return
      }
      if (read.result) store.put(read.result, 'previous')
      store.put(file, 'current')
    }
    tx.oncomplete = () => resolve()
    tx.onabort = () =>
      reject(
        conflict
          ? new Conflict('配置库已在另一页面修改。未覆盖，请核对后重试。')
          : Error('浏览器未能保存配置库，原有草稿未替换。'),
      )
  })
}

async function saveAccount(request: Request, id?: string) {
  const account = useAccountPreview()
  const patch = (await request.json()) as Partial<AdminUser> & { password?: string }
  if (
    !patch ||
    !Object.keys(patch).length ||
    Object.keys(patch).some(
      (k) => !['name', 'phone', 'email', 'role', 'enabled', 'password', 'version'].includes(k),
    )
  )
    return failure('账号字段无效。')
  const old = account.users.find((u) => u.id === id)
  if (id && !old) return failure('账号不存在。', 404)
  if (id && patch.version !== (old?.version ?? 1)) return failure('账号版本已变化。', 409)
  if ('role' in patch && (id || patch.role !== '只读用户'))
    return failure('请通过授权操作设置角色。', 403)
  if (patch.enabled === false && id) return failure('停用账号需独立核对。', 409)
  const { password, ...fields } = patch
  const user = { ...old, ...fields }
  if (
    typeof user.name !== 'string' ||
    typeof user.phone !== 'string' ||
    typeof user.email !== 'string' ||
    !user.role ||
    typeof user.enabled !== 'boolean' ||
    (password !== undefined && typeof password !== 'string')
  )
    return failure('账号资料无效。')
  try {
    if (id === account.current?.id) {
      if ('role' in fields || 'enabled' in fields) return failure('不能更改自己的权限。', 403)
      await account.changeProfile(user as AdminUser, password)
    } else await account.saveUser(user as AdminUser, id, password)
    return HttpResponse.json(
      id ? account.users.find((u) => u.id === id)! : account.users[account.users.length - 1],
      { status: id ? 200 : 201 },
    )
  } catch (e) {
    return fail(e)
  }
}
