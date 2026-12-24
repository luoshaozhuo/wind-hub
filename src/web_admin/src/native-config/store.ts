import { backupDatabase, type checkImport } from '../api/project'
import { writeHeaders, resource } from '../api/resource'
import { computed, ref, shallowRef } from 'vue'
import { API_BASE, ApiError, normalizeApiError } from '../api/client'
import { hasDisabledFarm, openConfig, projectChanges, type Snapshot } from './database'
import {
  bindDraftWriter,
  inspectFarmDatabase,
  openDatabase,
  setWorkingDraft,
  type FarmDraft,
} from './configDraft'

export const workingDatabase = computed(() => nativeDraft.value ?? openDatabase())
const scopedFarms = shallowRef<{ id: string; name: string }[]>([])
export const projectFarms = computed(() => workingDatabase.value?.farms ?? scopedFarms.value)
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
}
type Recovery = { fault_id: string; base_digest: string; backup_digest: string }
export const recovery = shallowRef<Recovery>()

export async function restoreWorkspace(expected: Recovery) {
  if (recovery.value !== expected) throw Error('故障状态已改变，请重新核对。')
  const check = await resource<Recovery & { confirmation_id: string }>('confirmations', {
    action: 'project.recovery',
    payload: expected,
  })
  if (
    !check.confirmation_id ||
    check.fault_id !== expected.fault_id ||
    check.base_digest !== expected.base_digest ||
    check.backup_digest !== expected.backup_digest
  )
    throw Error('恢复核对单不匹配。')
  const restored = await resource<{ base_digest: string }>('project/recovery', {
    ...expected,
    confirmation_id: check.confirmation_id,
  })
  if (restored.base_digest !== expected.base_digest) throw Error('恢复版本不一致，请重新加载。')
  channel?.postMessage('changed')
  window.location.reload()
}

async function reloadNative() {
  const token = ++generation
  const project = await resource<{
    base_digest: string
    recovery?: Recovery
    can_backup: boolean
    schema_version: string
    farms: { id: string; name: string }[]
  }>('project')
  if (token !== generation) return
  recovery.value = project.recovery
  if (project.recovery) {
    activate()
    scopedFarms.value = []
    throw Error('工作库缺失或损坏。可从最后提交的备份恢复，故障原件将保留。')
  }
  if (!project.base_digest || !Array.isArray(project.farms)) throw Error('项目摘要无效。')
  if (project.can_backup !== true) {
    const previous = nativeFarm.value
    activate()
    scopedFarms.value = project.farms
    selectNativeFarm(project.farms.find((f) => f.id === previous)?.id ?? project.farms[0]?.id ?? '')
    nativeError.value = ''
    return
  }
  const file = await decodeWorkingFile(await backupDatabase(project.base_digest), nativeFarm.value)
  if (file.hash !== project.base_digest || file.version !== project.schema_version)
    throw Error('项目摘要与备份不匹配。')
  if (token !== generation) return
  activate(file)
  nativeError.value = ''
}
export async function initializeNative(preferredFarm?: string | null) {
  if (initialized) return
  initialized = true
  bindDraftWriter(persistNative)
  nativeReady.value = false
  const token = generation + 1
  try {
    nativeFarm.value = preferredFarm ?? ''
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
  recovery.value = undefined
  generation++
  channel?.close()
  channel = undefined
  initialized = false
  nativeReady.value = false
  nativeError.value = ''
  nativeMode.value = false
  scopedFarms.value = []
  activate()
}
export async function replaceWorkingDatabase(input: Awaited<ReturnType<typeof checkImport>>) {
  const token = generation
  if (input.base_digest !== workingDatabase.value?.hash) throw Error('工作库已变化。')
  const receipt = await resource<{ base_digest: string }>('project/import', input)
  if (token !== generation || receipt.base_digest !== input.candidate_digest)
    throw Error('工作库已变化，请重新核对。')
  channel?.postMessage('changed')
  await reloadNative()
  if (workingDatabase.value?.hash !== input.candidate_digest)
    throw Error('工作库回读不一致，请重新核对。')
}
export async function persistNative(file: Snapshot | FarmDraft, expected: string | undefined) {
  const token = generation
  const previous = nativeDraft.value
  if (!expected || !previous || expected !== previous.hash || typeof file.bytes === 'string')
    throw Error('请重新加载正式结构的工作库。')
  const changes = await projectChanges(previous, file as Snapshot)
  if (!changes.length) return
  if (token !== generation || previous !== nativeDraft.value)
    throw Error('工作库已变化，请重新核对。')
  try {
    const receipt = await resource<{ base_digest: string; affected: unknown[] }>(
      'project/changes',
      { base_digest: expected, changes },
    )
    if (token !== generation || !receipt.base_digest || receipt.affected?.length !== changes.length)
      throw Error('变更回执不一致，请重新加载工作库。')
    channel?.postMessage('changed')
    await reloadNative()
    if (nativeDraft.value?.hash !== receipt.base_digest)
      throw Error('回读版本已变化，请核对最新记录。')
  } catch (e) {
    if (e instanceof ApiError && e.status === 409 && token === generation) await reloadNative()
    throw e
  }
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
  const disabled = await hasDisabledFarm(file, input.id, input.name)
  if (token !== generation) throw Error('工作库已变化，请核对风场列表。')
  if (!disabled) throw Error('返回的工作库中缺少新增风场，请重新加载。')
  generation++
  activate(file)
  channel?.postMessage('changed')
}
export async function commitPolicyBatch(expected: string, commit: () => Promise<string>) {
  const token = generation
  if (nativeDraft.value?.hash !== expected) throw Error('工作库已变化，请重新读取。')
  try {
    const digest = await commit()
    if (token !== generation) throw Error('会话或工作库已切换。')
    channel?.postMessage('changed')
    await reloadNative()
    if (nativeDraft.value?.hash !== digest) throw Error('回读版本已变化，请重新核对。')
  } catch (e) {
    if (e instanceof ApiError && e.status === 409 && token === generation) await reloadNative()
    throw e
  }
}
