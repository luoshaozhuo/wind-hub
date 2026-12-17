import { ref, shallowRef } from 'vue'
import { refreshEnabledFarms, type Snapshot } from './database'

export const nativeDraft = shallowRef<Snapshot>()
export const nativeMode = ref(false)
export const nativeFarm = ref('')
export const nativeReady = ref(false)
export const nativeError = ref('')
let dbOpening: Promise<IDBDatabase> | undefined
let channel: BroadcastChannel | undefined
let initialized = false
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
function activate(file?: Snapshot) {
  nativeDraft.value = file
  if (file && !file.farms.some(({ id }) => id === nativeFarm.value))
    selectNativeFarm(file.farms[0]?.id ?? '')
}
export function selectNativeFarm(id: string) {
  nativeFarm.value = id
  try {
    localStorage.setItem('windhub.native-config.farm', id)
  } catch {
    /* selection stays in memory */
  }
}
export function toggleNativeMode(active: boolean) {
  nativeMode.value = active
  try {
    localStorage.setItem('windhub.native-config.mode', active ? '1' : '0')
  } catch {
    /* mode stays in memory */
  }
}
async function reloadNative() {
  const db = await getStore()
  const req = db.transaction('files').objectStore('files').get('current')
  const file = await new Promise<Snapshot | undefined>((resolve, reject) => {
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
  activate(file ? await refreshEnabledFarms(file) : undefined)
}
export async function initializeNative(initial?: () => Promise<Snapshot | undefined>) {
  if (initialized) return
  initialized = true
  try {
    nativeMode.value = localStorage.getItem('windhub.native-config.mode') === '1'
    nativeFarm.value = localStorage.getItem('windhub.native-config.farm') ?? ''
    await reloadNative()
    if (!nativeDraft.value && initial) {
      const first = await initial()
      if (first && !nativeDraft.value) {
        try {
          await persistNative(first, undefined)
          toggleNativeMode(true)
          selectNativeFarm(first.farms[0]?.id ?? '')
        } catch (error) {
          if (!nativeDraft.value) throw error
          // Another tab already selected a DB while the initial working copy was loading.
        }
      }
    }
    if (typeof BroadcastChannel !== 'undefined') {
      channel = new BroadcastChannel('windhub-native-config-v1')
      channel.onmessage = () =>
        void reloadNative().catch((error) => {
          nativeError.value = String(error)
        })
    }
  } catch (error) {
    nativeError.value = error instanceof Error ? error.message : String(error)
  } finally {
    nativeReady.value = true
  }
}
export async function persistNative(file: Snapshot, expected: string | undefined) {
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
          ? Error('配置库已在另一页面修改。未覆盖，请核对后重试。')
          : Error('浏览器未能保存配置库，原有草稿未替换。'),
      )
  }).catch(async (error) => {
    if (conflict) await reloadNative()
    throw error
  })
  activate(file)
  channel?.postMessage('changed')
}
