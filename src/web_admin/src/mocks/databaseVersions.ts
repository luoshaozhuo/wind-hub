import { shallowRef } from 'vue'
import type { FarmDraft } from '../native-config/configDraft'

export type DatabaseVersion = {
  id: string
  name: string
  source: string
  createdAt: string
  database: FarmDraft
}
export type DeploymentTarget = {
  id: string
  module: string
  host: string
  ready: boolean
  reason: string
  runtime?: string
}
type Outcome = {
  id: string
  module: string
  host: string
  state: 'confirmed' | 'unavailable'
  reason: string
}
type FarmVersions = {
  versions: DatabaseVersion[]
  pushedId?: string
  pushedDatabase?: FarmDraft
  loaded: Record<string, string>
  notifications?: { versionId: string; outcomes: Outcome[] }
}
const storageKey = 'wind-hub.mock.database-versions.v1'
const empty = (): FarmVersions => ({ versions: [], loaded: {} })
function restore(): Record<string, FarmVersions> {
  try {
    return JSON.parse(localStorage.getItem(storageKey) ?? '{}')
  } catch {
    return {}
  }
}
const farms = shallowRef(restore())
export function refreshDatabaseVersions() {
  farms.value = restore()
}
export function farmVersions(id: string): FarmVersions {
  return Object.hasOwnProperty.call(farms.value, id) ? farms.value[id]! : empty()
}
const latest = (id: string) => farmVersions(id).versions[0]
export function latestVersion(id: string) {
  return latest(id)
}
function commit(id: string, next: FarmVersions) {
  if (!id) throw Error('请先选择风场。')
  const data = { ...farms.value, [id]: next }
  try {
    localStorage.setItem(storageKey, JSON.stringify(data))
  } catch {
    throw Error('浏览器存储空间不足，未更改版本或发布状态。请先下载需要保留的版本。')
  }
  farms.value = data
}
export function archiveDatabase(id: string, database: FarmDraft, name: string, source: string) {
  const state = farmVersions(id)
  const existing = state.versions.find((v) => v.database.hash === database.hash)
  if (existing) return existing
  const label = (name.trim() || '版本 ' + (state.versions.length + 1)).slice(0, 80)
  if (state.versions.some((v) => v.name === label)) throw Error('版本名称已存在，请换一个名称。')
  const version: DatabaseVersion = {
    id: database.hash,
    name: label,
    source,
    createdAt: new Date().toISOString(),
    database: JSON.parse(JSON.stringify(database)) as FarmDraft,
  }
  commit(id, { ...state, versions: [version, ...state.versions] })
  return version
}
export function preserveCurrent(id: string, database?: FarmDraft) {
  if (database && !farmVersions(id).versions.some((v) => v.id === database.hash))
    return archiveDatabase(id, database, '', '切换前留档')
}
export function serviceVersion(id: string) {
  const state = farmVersions(id)
  if (state.pushedDatabase?.hash === state.pushedId && state.pushedDatabase)
    return { id: state.pushedDatabase.hash, database: state.pushedDatabase }
  return state.versions.find((v) => v.id === state.pushedId)
}
function mustBeAvailable(available: boolean) {
  if (!available) throw Error('Config Service 当前不可用，未执行线上操作。')
}
export function initializeMockService(
  id: string,
  database: FarmDraft,
  available: boolean,
  targets: readonly DeploymentTarget[],
) {
  mustBeAvailable(available)
  if (serviceVersion(id)) return serviceVersion(id)!
  const state = farmVersions(id)
  const version = { id: database.hash, database }
  commit(id, {
    ...state,
    pushedId: version.id,
    pushedDatabase: database,
    loaded: Object.fromEntries(
      targets.filter((target) => target.ready).map((target) => [target.id, version.id]),
    ),
  })
  return version
}
export function pushCurrentDatabase(id: string, database: FarmDraft, available: boolean) {
  mustBeAvailable(available)
  const state = farmVersions(id)
  if (state.pushedId === database.hash) return
  commit(id, {
    ...state,
    pushedId: database.hash,
    pushedDatabase: database,
    notifications: undefined,
  })
}
export function pushVersion(id: string, versionId: string, available: boolean) {
  mustBeAvailable(available)
  const state = farmVersions(id)
  if (!state.versions.some((version) => version.id === versionId))
    throw Error('只能推送已保存的版本。')
  if (state.pushedId === versionId) return
  commit(id, { ...state, pushedId: versionId, notifications: undefined })
}
export function notifyModules(
  id: string,
  versionId: string,
  available: boolean,
  targets: readonly DeploymentTarget[],
) {
  mustBeAvailable(available)
  const state = farmVersions(id)
  if (state.pushedId !== versionId || !serviceVersion(id))
    throw Error('尚未确认 Config Service 持有这个版本，不能通知模块。')
  if (!targets.length) throw Error('当前风场没有可通知的已部署业务模块。')
  const loaded = { ...state.loaded }
  const outcomes = targets.map(({ id, module, host, ready, reason }): Outcome => {
    if (ready) loaded[id] = versionId
    return { id, module, host, state: ready ? 'confirmed' : 'unavailable', reason }
  })
  commit(id, { ...state, loaded, notifications: { versionId, outcomes } })
  return outcomes
}

// Read the process and configuration states independently. A receipt for an old
// version is useful evidence, but is not evidence of a new notification.
export function moduleVersionStatus(
  target: DeploymentTarget,
  state: FarmVersions,
  localHash?: string,
) {
  const loaded = state.loaded[target.id]
  const published = state.pushedId
  const notified = !!published && state.notifications?.versionId === published
  const matches = target.ready && !!published && loaded === published
  const localPending = !!localHash && localHash !== published
  const status = !target.ready
    ? loaded
      ? '仅上次确认'
      : '未确认在线版本'
    : matches
      ? localPending
        ? '沿用已发布配置'
        : '已确认'
      : !published
        ? '尚无已推送版本'
        : localPending
          ? '未确认已发布版本'
          : !notified
            ? '待通知加载'
            : '未确认加载'
  return { ...target, loaded: loaded ?? '—', matches, status }
}
