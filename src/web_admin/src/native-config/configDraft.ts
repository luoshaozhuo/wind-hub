import { shallowRef } from 'vue'
import type { WindFarmOption } from '../domain/projectConfig'
import { normalizeFarmId, validFarmId } from '../domain/projectConfig'
import { legacyPointCatalog, type PointCatalog } from '../domain/pointCatalog'
import { decodePointCatalog } from './sqlitePointCatalog'
import {
  applyNativePointGroupEdit,
  databaseCounts,
  insertNativeFarm,
  readNativeFarmDatabase,
  readNativeTasks,
  type NativeTaskKind,
  validateSQLite,
} from './nativeFarmDatabase'
import {
  draftSchema,
  draftTables,
  emptyDraftRows,
  type DraftRow,
  type DraftRows,
  type DraftTable,
} from '../domain/configDraftSchema'

const oldMarker = 'wind-hub-web-admin-mock-draft-v1'
const marker = 'wind-hub-web-admin-mock-draft-v2'
const openKey = ':working-database:'
const locks = new Set<string>()
export type FarmDraft = {
  version: string
  hash: string
  tables: number
  records: number
  rows: DraftRows
  pointCatalog?: PointCatalog
  origin?: { label: string; inputHash?: string }
  farms?: WindFarmOption[]
  scope?: Partial<Record<DraftTable, Record<string, string>>>
  native?: true
  nativePointGroupEdits?: boolean
  nativeFarmInserts?: boolean
  mockFarmRegistry?: boolean
  // The exact bytes whose digest is shown and whose file can be downloaded.
  bytes: string
}
const drafts = shallowRef<Record<string, FarmDraft>>({})
const opened = shallowRef<FarmDraft>()
export const openDatabase = () => opened.value
export function setWorkingDraft(file?: FarmDraft) {
  opened.value = file
}
type CommitDraft = (next: FarmDraft, expected: string) => Promise<void>
let commitDraft: CommitDraft | undefined
export function bindDraftWriter(writer: CommitDraft) {
  commitDraft = writer
}
async function persistDraft(next: FarmDraft, expected: string) {
  if (commitDraft) await commitDraft(next, expected)
  else setWorkingDraft(next)
}
export const reconcileDatabaseFarm = (options: WindFarmOption[], selected: string) =>
  options.some(({ id }) => id === selected) ? selected : ''
const scopedTables = [
  'device_groups',
  'instances',
  'collector_tasks',
  'delivery_tasks',
  'collector_routes',
] as const
const rowKey = (table: DraftTable, row: DraftRow) =>
  table === 'collector_routes' ? JSON.stringify(draftSchema[table].key.map((c) => row[c])) : row.id!
type Registry = { farms: WindFarmOption[]; scope: NonNullable<FarmDraft['scope']> }
function mockRegistryFor(database: FarmDraft): Registry {
  const farms = database.farms ?? []
  if (database.mockFarmRegistry) return { farms, scope: database.scope! }
  const owner = farms[0]?.id
  if (!owner && scopedTables.some((table) => database.rows[table].length))
    throw Error('当前 DB 的配置记录缺少风场归属，不能新增风场。')
  return {
    farms,
    scope: Object.fromEntries(
      scopedTables.map((table) => [
        table,
        Object.fromEntries(database.rows[table].map((row) => [rowKey(table, row), owner!])),
      ]),
    ),
  }
}
function validateRegistry(registry: Registry, rows: DraftRows) {
  const { farms, scope } = registry
  if (!Array.isArray(farms) || !scope || farms.length > 4500) throw Error('风场目录无效。')
  const ids = new Set<string>()
  const displayIds = new Set<string>()
  for (const farm of farms) {
    if (
      !farm ||
      typeof farm.id !== 'string' ||
      !farm.id.trim() ||
      farm.id.length > 500 ||
      typeof farm.name !== 'string' ||
      !farm.name.trim() ||
      farm.name.length > 500 ||
      displayIds.has(normalizeFarmId(farm.id))
    )
      throw Error('风场目录无效。')
    ids.add(farm.id)
    displayIds.add(normalizeFarmId(farm.id))
  }
  for (const table of scopedTables) {
    const ownership = scope[table]
    if (!ownership || Object.keys(ownership).length !== rows[table].length)
      throw Error('记录风场归属不完整。')
    for (const row of rows[table]) {
      const key = rowKey(table, row)
      const farm = ownership[key]
      if (!Object.prototype.hasOwnProperty.call(ownership, key) || !ids.has(farm ?? ''))
        throw Error('记录风场归属不完整。')
      for (const { id, ref } of draftSchema[table].fields) {
        if (
          row[id] &&
          ref &&
          scopedTables.some((candidate) => candidate === ref) &&
          scope[ref]?.[row[id]] !== farm
        )
          throw Error('禁止引用其他风场的配置。')
      }
    }
  }
}

function rowsForFarm(database: FarmDraft, farm: string): DraftRows {
  const rows = { ...database.rows }
  for (const table of draftTables) {
    const scope = database.scope?.[table]
    if (scope) rows[table] = rows[table].filter((row) => scope[rowKey(table, row)] === farm)
  }
  return rows
}
export function getFarmDraft(farm: string): FarmDraft | undefined {
  if (opened.value)
    return opened.value.farms?.some(({ id }) => id === farm) ? opened.value : undefined
  return Object.hasOwnProperty.call(drafts.value, farm) ? drafts.value[farm] : undefined
}
const commit = (next: Record<string, FarmDraft>) => {
  drafts.value = next
}
export function forgetFarmDraft(farm: string) {
  if (!getFarmDraft(farm)) return
  const next = { ...drafts.value }
  delete next[farm]
  commit(next)
}
const quote = (s: string) => '"' + s.replace(/"/g, '""') + '"'
let engine: ReturnType<typeof createEngine> | undefined
async function createEngine() {
  const [{ default: init }, { default: wasm }] = await Promise.all([
    import('sql.js'),
    import('sql.js/dist/sql-wasm.wasm?url'),
  ])
  return init({ locateFile: () => wasm })
}
const openEngine = () =>
  (engine ??= createEngine().catch((error: unknown) => {
    engine = undefined
    throw error
  }))
export const bytesOf = (draft: FarmDraft) =>
  Uint8Array.from(atob(draft.bytes), (x) => x.charCodeAt(0))
export async function previewNativeTasks(draft: FarmDraft, farm: string, kind: NativeTaskKind) {
  if (!draft.native || !draft.farms?.some(({ id }) => id === farm)) return []
  const { Database } = await openEngine()
  const db = new Database(bytesOf(draft))
  try {
    db.run('PRAGMA trusted_schema=OFF; PRAGMA query_only=ON;')
    return readNativeTasks(db, farm, kind)
  } finally {
    db.close()
  }
}
export function toBase64(bytes: Uint8Array) {
  let data = ''
  for (let i = 0; i < bytes.length; i += 8192)
    data += String.fromCharCode(...bytes.subarray(i, i + 8192))
  return btoa(data)
}
function normalized(table: DraftTable, raw: DraftRow) {
  const result: DraftRow = {}
  for (const f of draftSchema[table].fields) {
    const value = String(raw[f.id] ?? '').trim()
    if (value.length > 500) throw Error(f.label + '最多 500 字。')
    if (!value && f.required) throw Error('请填写' + f.label + '。')
    if (value && f.options && !f.options.includes(value)) throw Error(f.label + '取值不支持。')
    if (f.id === 'port' && value && (!/^\d+$/.test(value) || +value < 1 || +value > 65535))
      throw Error('端口必须是 1 至 65535 的整数。')
    if (
      ['scale', 'offset', 'interval'].includes(f.id) &&
      value &&
      (!Number.isFinite(+value) || (f.id === 'interval' && +value <= 0))
    )
      throw Error(f.label + '必须是' + (f.id === 'interval' ? '正' : '') + '数值。')
    result[f.id] = value
  }
  return result
}
function checkedRows(current: DraftRows): DraftRows {
  const rows = emptyDraftRows()
  let count = 0
  for (const table of draftTables) {
    const source = current[table]
    if (!Array.isArray(source)) throw Error('配置表缺失：' + draftSchema[table].label)
    count += source.length
    if (count > 4500) throw Error('Mock 配置库最多 4500 条业务记录。')
    rows[table] = source.map((row) => normalized(table, row))
  }
  return rows
}
async function digest(bytes: Uint8Array) {
  return Array.from(
    new Uint8Array(await crypto.subtle.digest('SHA-256', Uint8Array.from(bytes))),
    (v) => v.toString(16).padStart(2, '0'),
  ).join('')
}

export async function buildFarmDatabase(
  farm: string,
  current: DraftRows,
  version = '当前 DB',
  pointCatalog?: PointCatalog,
  registry?: Registry,
): Promise<FarmDraft> {
  const rows = checkedRows(current)
  if (registry) validateRegistry(registry, rows)
  for (const instance of rows.instances) {
    const model = rows.device_models.find((row) => row.id === instance.model)
    if (!model || model.type_id !== instance.type_id) throw Error('设备型号必须来自所选设备类型。')
    const group = rows.device_groups.find((row) => row.id === instance.group_id)
    if (group?.type_id && group.type_id !== instance.type_id)
      throw Error('设备分组与实例类型不一致。')
  }
  const { Database } = await openEngine()
  const db = new Database()
  try {
    db.run(
      'PRAGMA foreign_keys=ON; BEGIN; CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);',
    )
    for (const [key, value] of [
      ['format', marker],
      ['farm_id', farm],
      ['config_version', version],
    ])
      db.run('INSERT INTO metadata VALUES (?,?)', [key!, value!])
    if (registry)
      db.run('INSERT INTO metadata VALUES (?,?)', ['farm_registry', JSON.stringify(registry)])
    if (pointCatalog)
      db.run('INSERT INTO metadata VALUES (?,?)', ['point_catalog', JSON.stringify(pointCatalog)])
    for (const table of draftTables) {
      const { fields, key } = draftSchema[table]
      const ddl = fields.map(
        (f) =>
          quote(f.id) +
          (f.integer ? ' INTEGER' : ' TEXT') +
          (f.required ? ' NOT NULL' : '') +
          (f.ref
            ? ' REFERENCES ' + quote(f.ref) + '("id") ON DELETE RESTRICT ON UPDATE RESTRICT'
            : ''),
      )
      db.run(
        'CREATE TABLE ' +
          quote(table) +
          ' (' +
          [...ddl, 'PRIMARY KEY (' + key.map(quote).join(',') + ')'].join(',') +
          ')',
      )
      const params = fields.map(() => '?').join(',')
      for (const row of rows[table])
        db.run(
          'INSERT INTO ' + quote(table) + ' VALUES (' + params + ')',
          fields.map((f) => (!row[f.id] ? null : f.integer ? Number(row[f.id]) : row[f.id]!)),
        )
    }
    db.run('COMMIT;')
    const bytes = Uint8Array.from(db.export())
    return {
      version,
      hash: await digest(bytes),
      ...databaseCounts(db),
      rows,
      pointCatalog,
      ...(registry && { ...registry, mockFarmRegistry: true }),
      bytes: toBase64(bytes),
    }
  } catch (error) {
    const message = error instanceof Error ? error.message : ''
    if (message.includes('FOREIGN KEY'))
      throw Object.assign(Error('该记录被其他配置引用，或所选引用不存在。请先检查关联。'), {
        cause: error,
      })
    if (message.includes('UNIQUE'))
      throw Object.assign(Error('编号或关联已存在。'), { cause: error })
    throw error
  } finally {
    db.close()
  }
}
function mergeMockFarmRows(database: FarmDraft, farm: string, rows: DraftRows) {
  const registry = mockRegistryFor(database)
  const merged = { ...rows }
  const scope = { ...registry.scope }
  for (const table of scopedTables) {
    const previousOwners = scope[table]!
    const otherFarms = database.rows[table].filter(
      (row) => previousOwners[rowKey(table, row)] !== farm,
    )
    const preserved = new Set(otherFarms.map((row) => rowKey(table, row)))
    if (rows[table].some((row) => preserved.has(rowKey(table, row))))
      throw Error('编号或关联已被其他风场使用。')
    merged[table] = [...otherFarms, ...rows[table]]
    scope[table] = Object.fromEntries(
      merged[table].map((row) => {
        const key = rowKey(table, row)
        return [key, preserved.has(key) ? previousOwners[key]! : farm]
      }),
    )
  }
  return { rows: merged, registry: { ...registry, scope } }
}

export function canAddFarmToOpenedDatabase() {
  return !!opened.value && (!opened.value.native || opened.value.nativeFarmInserts !== false)
}

export async function addFarmToOpenedDatabase(farm: WindFarmOption): Promise<void> {
  const previous = opened.value
  if (!previous || !canAddFarmToOpenedDatabase()) throw Error('当前 DB 不支持新增风场。')
  const id = normalizeFarmId(farm.id)
  const name = farm.name.trim()
  if (!validFarmId(id) || !name || name.length > 500) throw Error('请填写有效的风场 ID 和名称。')
  if (previous.farms?.some((item) => normalizeFarmId(item.id) === id))
    throw Error('风场 ID 已存在。')
  if (locks.has(openKey)) throw Error('正在保存当前 DB，请稍后再试。')
  locks.add(openKey)
  try {
    const { Database } = await openEngine()
    const db = new Database(bytesOf(previous))
    try {
      db.run('PRAGMA trusted_schema=OFF; PRAGMA query_only=ON;')
      let projection: Partial<FarmDraft>
      if (previous.native) {
        insertNativeFarm(db, { id, name })
        projection = readNativeFarmDatabase(db)
      } else {
        const { farms, scope } = mockRegistryFor(previous)
        const registry = { farms: [...farms, { id, name }], scope }
        validateRegistry(registry, previous.rows)
        // Edit the opened SQLite directly; retain any data not projected by the editor.
        db.run('PRAGMA query_only=OFF; PRAGMA foreign_keys=ON; BEGIN IMMEDIATE;')
        db.run('INSERT OR REPLACE INTO metadata(key,value) VALUES (?,?)', [
          'farm_registry',
          JSON.stringify(registry),
        ])
        validateSQLite(db)
        db.run('COMMIT; PRAGMA query_only=ON;')
        projection = { ...registry, ...databaseCounts(db), mockFarmRegistry: true }
      }
      const bytes = Uint8Array.from(db.export())
      if (bytes.length > 1024 * 1024) throw Error('SQLite 修改后超过 1 MiB，未保存。')
      const hash = await digest(bytes)
      if (opened.value !== previous) throw Error('当前 DB 已更换，未保存本次修改。')
      await persistDraft(
        { ...previous, ...projection, hash, bytes: toBase64(bytes) },
        previous.hash,
      )
    } finally {
      db.close()
    }
  } finally {
    locks.delete(openKey)
  }
}

export async function saveFarmDraft(
  farm: string,
  rows: DraftRows,
  version = getFarmDraft(farm)?.version ?? '当前 DB',
  pointCatalog = getFarmDraft(farm)?.pointCatalog,
) {
  if (!farm) throw Error('请先选择风场。')
  if (opened.value && !opened.value.farms?.some(({ id }) => id === farm))
    throw Error('当前 DB 不包含该风场。')
  const lock = opened.value ? openKey : farm
  if (locks.has(lock)) throw Error('正在保存该风场配置，请稍后再试。')
  locks.add(lock)
  try {
    const previous = getFarmDraft(farm)
    if (
      previous?.native &&
      opened.value &&
      draftTables.some(
        (table) =>
          table !== 'point_groups' &&
          JSON.stringify(rows[table]) !== JSON.stringify(rowsForFarm(previous, farm)[table]),
      )
    )
      throw Error('原生 DB 暂仅支持测点分组编辑。')
    const next = previous?.native
      ? await editNativeDraft(
          previous,
          opened.value ? { ...previous.rows, point_groups: rows.point_groups } : rows,
        )
      : opened.value && previous
        ? await (async () => {
            const merged = mergeMockFarmRows(previous, farm, rows)
            return buildFarmDatabase(
              previous.farms?.[0]?.id ?? farm,
              merged.rows,
              version,
              pointCatalog,
              merged.registry,
            )
          })()
        : await buildFarmDatabase(farm, rows, version, pointCatalog)
    next.origin = previous?.origin
    if (opened.value) {
      if (opened.value !== previous) throw Error('当前 DB 已更换，未保存本次修改。')
      next.farms ??= previous?.farms
      await persistDraft(next, previous!.hash)
    } else commit({ ...drafts.value, [farm]: next })
    return next
  } finally {
    locks.delete(lock)
  }
}
export function selectFarmDatabase(farm: string, database: FarmDraft, origin = database.origin) {
  if (!farm || locks.has(farm)) throw Error('当前风场未就绪，或配置正在保存。')
  commit({ ...drafts.value, [farm]: { ...database, origin } })
}
async function editNativeDraft(previous: FarmDraft, rows: DraftRows): Promise<FarmDraft> {
  if (
    !previous.nativePointGroupEdits ||
    draftTables.some(
      (table) =>
        table !== 'point_groups' &&
        JSON.stringify(rows[table]) !== JSON.stringify(previous.rows[table]),
    )
  )
    throw Error('原生 DB 暂仅支持测点分组编辑，其他业务表不会转换或覆盖。')
  const old = new Map(previous.rows.point_groups.map((row) => [row.id, row]))
  const editable = rows.point_groups.map((row) => {
    const original = old.get(row.id)
    // Keep untouched native labels/IDs exactly as they were, including whitespace or long descriptions.
    return original && original.name === row.name ? original : normalized('point_groups', row)
  })
  if (JSON.stringify(editable) === JSON.stringify(previous.rows.point_groups)) return previous
  const { Database } = await openEngine()
  const db = new Database(bytesOf(previous))
  try {
    db.run('PRAGMA trusted_schema=OFF; PRAGMA query_only=ON;')
    applyNativePointGroupEdit(db, previous.rows, { ...rows, point_groups: editable })
    const projection = readNativeFarmDatabase(db)
    const bytes = Uint8Array.from(db.export())
    if (bytes.length > 1024 * 1024) throw Error('SQLite 修改后超过 1 MiB，未保存。')
    return { ...projection, native: true, bytes: toBase64(bytes), hash: await digest(bytes) }
  } finally {
    db.close()
  }
}
export async function importFarmDraft(farm: string, bytes: ArrayBuffer) {
  const { database } = await inspectFarmDatabase(farm, bytes)
  selectFarmDatabase(farm, database)
  return database
}

export async function inspectFarmDatabase(farm: string, bytes: ArrayBuffer) {
  const original = new Uint8Array(bytes.slice(0))
  if (
    original.length < 512 ||
    original.length > 1024 * 1024 ||
    new TextDecoder().decode(original.slice(0, 16)) !== 'SQLite format 3\x00'
  )
    throw Error('请选择完整、未超过 1 MiB 的 SQLite 配置库。')
  const { Database } = await openEngine()
  const db = new Database(original)
  const rows = emptyDraftRows()
  let version = 'Mock 草稿'
  let fileFarm: string
  let legacy = false
  let registry: Registry | undefined
  let pointCatalog: PointCatalog | undefined
  let counts: { tables: number; records: number }
  try {
    db.run('PRAGMA trusted_schema=OFF; PRAGMA query_only=ON;')
    if (
      db.exec(
        "SELECT name FROM sqlite_schema WHERE name IN ('pt_business_point', 'meta_db_version') LIMIT 1",
      )[0]?.values.length
    ) {
      const projection = readNativeFarmDatabase(db)
      return {
        database: {
          ...projection,
          native: true as const,
          hash: await digest(original),
          bytes: toBase64(original),
        },
      }
    }
    const schema =
      db.exec("SELECT name, type, sql FROM sqlite_schema WHERE type <> 'index'")[0]?.values ?? []
    // Do not read from injected views, virtual tables or schemas with triggers.
    if (
      schema.length > draftTables.length + 1 ||
      schema.some(
        ([name, type, sql]) =>
          type !== 'table' ||
          !['metadata', ...draftTables].includes(String(name)) ||
          !/^CREATE TABLE\b/i.test(String(sql)),
      )
    )
      throw Error('只接受本预览导出的配置库或提供的 SQLite 样例。')
    const meta = new Map(
      db.exec('SELECT key, value FROM metadata')[0]?.values as [string, string][] | undefined,
    )
    fileFarm = meta.get('farm_id') ?? ''
    legacy = meta.get('format') === oldMarker
    if (!legacy && meta.get('format') !== marker) throw Error('不是本预览导出的 SQLite 配置库。')
    const expected = legacy
      ? draftTables.filter((t) => t !== 'device_models' && t !== 'device_groups')
      : draftTables
    if (
      schema.length !== expected.length + 1 ||
      expected.some((t) => !schema.some(([n]) => n === t))
    )
      throw Error('配置库缺少必要表。')
    validateSQLite(db)
    counts = databaseCounts(db)
    version = meta.get('config_version')?.slice(0, 80) || version
    const savedRegistry = meta.get('farm_registry')
    if (savedRegistry) registry = JSON.parse(savedRegistry) as Registry
    const savedCatalog = meta.get('point_catalog')
    if (savedCatalog) pointCatalog = decodePointCatalog(savedCatalog)
    for (const name of expected) {
      const fields = draftSchema[name].fields.filter(
        (f) => !legacy || !['derived_from', 'group_id'].includes(f.id),
      )
      const result = db.exec(
        'SELECT ' +
          fields.map((f) => quote(f.id)).join(',') +
          ' FROM ' +
          quote(name) +
          ' LIMIT 4501',
      )[0]
      rows[name] = (result?.values ?? []).map((values) =>
        Object.fromEntries(fields.map((f, i) => [f.id, String(values[i] ?? '')])),
      )
    }
  } finally {
    db.close()
  }
  // Validate against a trusted schema, but do not rewrite imported file bytes.
  const checked = await buildFarmDatabase(
    farm,
    legacy ? upgradeV1(rows) : rows,
    version,
    pointCatalog ?? legacyPointCatalog(rows),
    registry,
  )
  return {
    database: {
      ...checked,
      ...counts,
      farms: registry?.farms ?? (fileFarm ? [{ id: fileFarm, name: fileFarm }] : []),
      hash: await digest(original),
      bytes: toBase64(original),
    },
  }
}

/** Older files stored a free-text model and task group; retain their values as catalog IDs. */
function upgradeV1(old: DraftRows): DraftRows {
  const next = {
    ...emptyDraftRows(),
    ...old,
    device_models: [] as DraftRow[],
    device_groups: [] as DraftRow[],
  }
  const used = new Map<string, string>()
  next.instances = (next.instances ?? []).map((row) => {
    const model = row.model || 'legacy-model'
    let id = model
    while (used.has(id) && used.get(id) !== row.type_id) id += '-' + (row.type_id || 'legacy')
    if (!used.has(id)) {
      used.set(id, row.type_id!)
      next.device_models.push({
        id,
        name: model,
        type_id: row.type_id!,
        table_id: row.table_id || '',
      })
    }
    return { ...row, model: id }
  })
  for (const id of new Set(next.collector_tasks.map((row) => row.device_group).filter(Boolean)))
    next.device_groups.push({ id: id!, name: id! })
  return next
}

export function workingFarmRows(farm: string): DraftRows {
  const stored = getFarmDraft(farm)
  if (!stored) return emptyDraftRows()
  if (opened.value) return rowsForFarm(stored, farm)
  return Array.isArray(stored.rows.device_models) ? stored.rows : upgradeV1(stored.rows)
}
