import { setRegistry } from './registry'
import type { EventInput, ProfileInput } from '../domain/admin'
import { http, HttpResponse } from 'msw'
import { useAccountPreview } from '../stores/accountPreview'
import { useAuditPreview } from '../stores/auditPreview'
import type { SessionInfo } from '../stores/session'
import { decodeWorkingFile, type FarmCreation } from '../native-config/store'
import { validFarmId } from '../domain/projectConfig'
import { appendFarm, type Snapshot } from '../native-config/database'
import { loadStartupDatabase } from '../native-config/startupDatabase'
import { bytesOf, type FarmDraft } from '../native-config/configDraft'
function session() {
  const account = useAccountPreview()
  const result: SessionInfo = {
    current: account.current ?? null,
    passwordRequired: account.passwordRequired,
    label: 'MOCK 预览',
    notice: '独立演示数据，未连接现场设备',
    help: {
      vendor: 'wind-hub（演示）',
      license: 'MOCK-WIND-HUB',
      note: '演示授权 ID 不是正式授权。',
    },
  }
  return HttpResponse.json(result)
}
function fail(error: unknown, status = 400) {
  return HttpResponse.json(
    { error: { message: error instanceof Error ? error.message : '操作失败。' } },
    { status },
  )
}
const root = '*/api/v1/admin'
export const adminResources = [
  http.get(root + '/session', session),
  http.post(root + '/session', async ({ request }) => {
    try {
      const { action, input, password } = (await request.json()) as {
        action: string
        input: ProfileInput
        password: string
      }
      const account = useAccountPreview()
      if (action === 'logout') account.signOut()
      else if (action === 'login') await account.signIn(password)
      else if (action === 'profile') await account.changeProfile(input, password)
      else throw Error('未知会话操作。')
      return session()
    } catch (e) {
      return fail(e)
    }
  }),
  http.post(root + '/audit', async ({ request }) => {
    const actor = useAccountPreview().current?.name
    if (!actor) return fail(Error('请先登录。'), 401)
    const { event, id, result } = (await request.json()) as {
      event: EventInput
      id: string
      result: EventInput['result']
    }
    const audit = useAuditPreview()
    if (event) return HttpResponse.json({ id: audit.record({ ...event, actor }) })
    if (!id || !result) return fail(Error('缺少审计记录。'))
    audit.settle(id, result)
    return HttpResponse.json({ id })
  }),
  http.get(root + '/database', async () => {
    try {
      const file = await currentFile()
      setRegistry('inventory' in file ? file.inventory : undefined)
      return new HttpResponse(binary(file), {
        headers: { 'Content-Type': 'application/vnd.sqlite3', 'Cache-Control': 'no-store' },
      })
    } catch (e) {
      return fail(e, 500)
    }
  }),
  http.post(root + '/farms', async ({ request }) => {
    try {
      const file = await currentFile()
      if (typeof file.bytes === 'string') throw Error('新建风场需要 2.1.0 工作库。')
      if (request.headers.get('If-Match') !== '"' + file.hash + '"')
        throw new Conflict('工作库已变化，请核对后重试。')
      const { id, name, source, basis } = (await request.json()) as FarmCreation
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
        headers: { 'Content-Type': 'application/vnd.sqlite3', 'Cache-Control': 'no-store' },
      })
    } catch (e) {
      return fail(e, e instanceof Conflict ? 409 : 400)
    }
  }),
  http.put(root + '/database', async ({ request }) => {
    try {
      const file = await decodeWorkingFile(new Uint8Array(await request.arrayBuffer()), '')
      await write(file, request.headers.get('If-Match')?.replace(/"/g, ''))
      setRegistry('inventory' in file ? file.inventory : undefined)
      return HttpResponse.json({ hash: file.hash })
    } catch (e) {
      return fail(e, e instanceof Conflict ? 409 : 400)
    }
  }),
]
class Conflict extends Error {}
type WorkingFile = Snapshot | FarmDraft
const binary = (file: WorkingFile) =>
  typeof file.bytes === 'string' ? bytesOf(file as FarmDraft) : file.bytes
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
  const file = previousDatabase() ?? (await loadStartupDatabase(() => false))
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
    const req = indexedDB.open('windhub-native-config-v1', 1)
    req.onupgradeneeded = () => req.result.createObjectStore('files')
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  }).catch((e) => {
    dbOpening = undefined
    throw e
  }))
}
async function write(file: WorkingFile, expected: string | undefined) {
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
