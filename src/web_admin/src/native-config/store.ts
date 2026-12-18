import { writeHeaders } from '../api/resource'
import { computed, ref, shallowRef } from 'vue'
import { API_BASE, ApiError, normalizeApiError } from '../api/client'
import { openConfig, type Snapshot } from './database'
import {
  bindDraftWriter,
  bytesOf,
  inspectFarmDatabase,
  openDatabase,
  setWorkingDraft,
  type FarmDraft,
} from './configDraft'

export const workingDatabase = computed(() => nativeDraft.value ?? openDatabase())
let generation = 0
export async function decodeWorkingFile(bytes: Uint8Array<ArrayBuffer>, farm: string) {
  try {
    return await openConfig(bytes)
  } catch (original) {
    try {
      return (await inspectFarmDatabase(farm, bytes.buffer)).database
    } catch {
      throw original
    }
  }
}

export const nativeDraft = shallowRef<Snapshot>()
export const nativeMode = ref(false)
export const nativeFarm = ref('')
export const nativeReady = ref(false)
export const nativeError = ref('')
let channel: BroadcastChannel | undefined
let initialized = false
function activate(file?: Snapshot | FarmDraft) {
  const native = file && typeof file.bytes !== 'string' ? (file as Snapshot) : undefined
  setWorkingDraft(native ? undefined : (file as FarmDraft | undefined))
  nativeDraft.value = native
  nativeMode.value = !!native
  if (!file) {
    nativeFarm.value = ''
    return
  }
  if (!file.farms?.some(({ id }) => id === nativeFarm.value))
    selectNativeFarm(file.farms?.[0]?.id ?? '')
}
export function selectNativeFarm(id: string) {
  nativeFarm.value = id
  try {
    localStorage.setItem('windhub.native-config.farm', id)
  } catch {
    /* selection stays in memory */
  }
}
const endpoint = API_BASE + '/api/v1/admin/database'
async function reloadNative() {
  const token = ++generation
  const response = await fetch(endpoint, { cache: 'no-store', signal: AbortSignal.timeout(20000) })
  if (!response.ok)
    throw normalizeApiError(await response.json().catch(() => null), response.status)
  const file = await decodeWorkingFile(
    new Uint8Array(await response.arrayBuffer()),
    nativeFarm.value,
  )
  if (token !== generation) return
  activate(file)
  nativeError.value = ''
}
export async function initializeNative() {
  if (initialized) return
  initialized = true
  bindDraftWriter(persistNative)
  nativeReady.value = false
  const token = generation + 1
  try {
    try {
      nativeFarm.value = localStorage.getItem('windhub.native-config.farm') ?? ''
    } catch {
      /* session only */
    }
    await reloadNative()
    if (token !== generation) return
    if (typeof BroadcastChannel !== 'undefined') {
      channel = new BroadcastChannel('windhub-native-config-v1')
      channel.onmessage = () =>
        void reloadNative().catch((e) => {
          nativeError.value = String(e)
        })
    }
  } catch (e) {
    if (token !== generation) return
    initialized = false
    nativeError.value = e instanceof Error ? e.message : '读取工作库失败。'
  } finally {
    if (token === generation) nativeReady.value = true
  }
}
export function resetNative() {
  generation++
  channel?.close()
  channel = undefined
  initialized = false
  nativeReady.value = false
  nativeError.value = ''
  nativeMode.value = false
  activate()
}
export async function persistNative(file: Snapshot | FarmDraft, expected: string | undefined) {
  const token = generation
  const response = await fetch(endpoint, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/vnd.sqlite3',
      ...(expected ? { 'If-Match': '"' + expected + '"' } : { 'If-None-Match': '*' }),
    },
    body: typeof file.bytes === 'string' ? bytesOf(file as FarmDraft) : file.bytes,
    signal: AbortSignal.timeout(20000),
  })
  const result = await response.json().catch(() => null)
  if (token !== generation) throw Error('工作库已切换，请重新核对。')
  if (response.status === 409 || response.status === 412) await reloadNative()
  if (!response.ok) throw normalizeApiError(result, response.status)
  if (result?.hash !== file.hash)
    throw new ApiError('保存结果与提交版本不一致，请重新读取工作库。', 502)
  generation++
  activate(file)
  channel?.postMessage('changed')
}

export type FarmCreation = { id: string; name: string; source: string; basis: 'current' | 'blank' }
export async function requestFarmCreation(input: FarmCreation, expected: string) {
  const token = generation
  const response = await fetch(API_BASE + '/api/v1/admin/farms', {
    method: 'POST',
    credentials: 'include',
    redirect: 'error',
    headers: {
      ...writeHeaders(),
      'Content-Type': 'application/json',
      'If-Match': '"' + expected + '"',
    },
    body: JSON.stringify(input),
    signal: AbortSignal.timeout(20000),
  })
  if (!response.ok) {
    if (token === generation && (response.status === 409 || response.status === 412))
      await reloadNative()
    throw normalizeApiError(await response.json().catch(() => null), response.status)
  }
  const file = await openConfig(new Uint8Array(await response.arrayBuffer()))
  if (token !== generation) throw Error('工作库已变化，请核对风场列表。')
  if (response.status !== 201 || response.headers.get('ETag') !== '"' + file.hash + '"')
    throw Error('风场创建结果版本不一致，请重新读取工作库。')
  if (!file.farms.some((f) => f.id === input.id))
    throw Error('返回的工作库中缺少新增风场，请重新加载。')
  generation++
  activate(file)
  channel?.postMessage('changed')
}
