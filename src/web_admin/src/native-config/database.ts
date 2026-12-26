import infrastructureDDL from './infrastructure.sql?raw'
import {
  changeInventory,
  hasInventory,
  readInventory,
  type Change,
  type Inventory,
} from './inventory'
import type { TableView } from '../domain/tableControls'
import type { Database, Value } from 'sql.js'
import {
  allowed,
  childKey,
  childTables,
  readonlyTables,
  graphDictionaryFields,
  type GraphDictionaryTable,
  type Table,
} from './catalog'
import { modelGroupName } from './configMap'
import resourceContracts from './contracts.json'
import template10 from './template-1.0.0.sql?raw'
import template21 from './template-2.1.0.sql?raw'

import template23 from './template-2.3.0.sql?raw'
import graphSchema from './template-2.5.0.sql?raw'
import taskSchema from './template-2.4.0.sql?raw'
export type Version = '1.0.0' | '2.1.0' | '2.3.0' | '2.4.0' | '2.5.0'
export type Row = Record<string, Value>
export type Input = Record<string, string | null>
export type Column = {
  name: string
  type: string
  required: boolean
  defaultSql: string | null
  key: number
  reference?: [string, string]
}
export type Snapshot = {
  inventory?: Inventory
  hash: string
  version: Version
  bytes: Uint8Array<ArrayBuffer>
  farms: { id: string; name: string }[]
}
// Two released schema shapes share the same user-facing version.
const sinkCheck = 'CHECK(max_inflight_per_sink<=max_inflight_global),'
const template21Pull = template21.replace(
  ',\n' + sinkCheck,
  ', "pull_max_messages" INTEGER NOT NULL DEFAULT 1024 CHECK(pull_max_messages BETWEEN 1 AND 4096), ' +
    '"pull_max_bytes" INTEGER NOT NULL DEFAULT 16777216 CHECK(pull_max_bytes BETWEEN 1024 AND 67108864), ' +
    '"pull_max_wait_ms" INTEGER NOT NULL DEFAULT 100 CHECK(pull_max_wait_ms BETWEEN 1 AND 1000),\n' +
    sinkCheck,
)
const quote = (x: string) => '"' + x.replace(/"/g, '""') + '"'
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)
let engine: ReturnType<typeof init> | undefined
async function init() {
  const [{ default: sql }, { default: wasm }] = await Promise.all([
    import('sql.js'),
    import('sql.js/dist/sql-wasm.wasm?url'),
  ])
  return sql({ locateFile: () => wasm })
}
const getEngine = () =>
  (engine ??= init().catch((error) => {
    engine = undefined
    throw error
  }))
function query(db: Database, sql: string, args: Value[] = []) {
  if (!args.length) return db.exec(sql)[0]?.values ?? []
  const statement = db.prepare(sql, args)
  try {
    const result: Value[][] = []
    while (statement.step()) result.push(statement.get())
    return result
  } finally {
    statement.free()
  }
}
export function rows(db: Database, sql: string, args: Value[] = []) {
  // Obtain column names through SQLite's parser even when a result happens to be empty.
  const statement = db.prepare(sql, args)
  try {
    const names = statement.getColumnNames()
    const result: Row[] = []
    while (statement.step())
      result.push(Object.fromEntries(statement.get().map((v, i) => [names[i]!, v])))
    return result
  } finally {
    statement.free()
  }
}
const schema = (db: Database) =>
  query(
    db,
    "SELECT type, name, tbl_name, sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*' ORDER BY type,name",
  )
function versionOf(db: Database): Version {
  const value = query(db, 'SELECT version FROM meta_db_version')
  if (same(value, [['2.5.0']])) return '2.5.0'
  if (same(value, [['2.4.0']])) return '2.4.0'
  if (same(value, [['2.3.0']])) return '2.3.0'
  if (same(value, [['2.1.0']])) return '2.1.0'
  if (same(value, [['1.0.0']])) return '1.0.0'
  throw Error('此文件不是受支持的 WindHub 配置库（1.0.0 / 2.1.0 / 2.3.0 / 2.4.0 / 2.5.0）。')
}
function basicIntegrity(db: Database) {
  if (hasInventory(db) && query(db, 'SELECT 1 FROM infrastructure_conflict LIMIT 1').length)
    throw Error('连接参数与基础设施绑定冲突，请在基础设施实例中更换依赖。')
  if (!same(query(db, 'PRAGMA quick_check(1)'), [['ok']])) throw Error('SQLite 完整性检查失败。')
  if (query(db, 'PRAGMA foreign_key_check').length) throw Error('存在无效引用，请先补齐关联记录。')
  if (!same(query(db, 'SELECT id FROM serv_configuration ORDER BY id'), [['configuration']]))
    throw Error('配置库必须包含唯一的 configuration 自身记录。')
}
const modelProtocolRule = '设备协议与型号点表不一致'
const deliveryCollectorRule = '分发任务缺少对应设备分组的采集任务'
const deliveryModeRule = '分发模式与输出类型不匹配'
const deliveryGatewayRule = '网关输出与分发任务不在同一风场'

const relationshipRules = [
  {
    message: modelProtocolRule,
    recordTable: 'inst_device',
    watched: ['inst_device', 'dev_model', 'pt_table'],
  },
  {
    message: deliveryCollectorRule,
    recordTable: 'task_delivery',
    watched: ['task_delivery', 'task_collector'],
  },
  {
    message: deliveryModeRule,
    recordTable: 'task_delivery',
    watched: ['task_delivery', 'inst_sink'],
  },
  {
    message: deliveryGatewayRule,
    recordTable: 'task_delivery',
    watched: ['task_delivery', 'inst_sink', 'task_gateway', 'serv_gateway', 'serv_sink'],
  },
] as const
const relationshipSql = new Map(
  resourceContracts.map(([message, sql]) => [message, sql!.replace(/ LIMIT 1$/i, '')]),
)
function watchedRelationships(db: Database, table: Table) {
  return relationshipRules
    .filter((r) => (r.watched as readonly string[]).includes(table))
    .map((rule) => {
      const sql = relationshipSql.get(rule.message)
      if (!sql) throw Error('缺少配置校验规则。')
      const read = () => query(db, sql).map(([id]) => String(id))
      return { ...rule, read, before: new Set(read()) }
    })
}
export function collectionMembers(file: Snapshot, farm: string) {
  return withDb(file, (db) =>
    query(
      db,
      `SELECT g.device_group,d.model_id,d.id,t.id
 FROM dev_group_member g JOIN inst_device d ON d.id=g.device_id
 LEFT JOIN (SELECT a.id,a.device_group,a.model_id,c.farm_id FROM task_collector a JOIN serv_collector c ON a.collector_id=c.id WHERE c.enabled AND a.enabled AND NOT a.retired) t
 ON t.model_id=d.model_id AND t.farm_id=g.farm_id AND EXISTS(SELECT 1 FROM dev_group_member m WHERE m.device_id=d.id AND m.device_group=t.device_group)
 WHERE g.farm_id=? ORDER BY d.id,t.id`,
      [farm],
    ).map(([group, model, id, task]) => ({
      group: String(group),
      model: String(model),
      id: String(id),
      task: task === null ? '' : String(task),
    })),
  )
}
export function deviceMembership(file: Snapshot, farm: string, id: string) {
  return withDb(file, (db) =>
    query(
      db,
      'SELECT g."group",m.device_id FROM dev_group g LEFT JOIN dev_group_member m ON g.farm_id=m.farm_id AND g."group"=m.device_group AND m.device_id=? WHERE g.farm_id=? ORDER BY 1',
      [id, farm],
    ).map(([group, member]) => ({ group: String(group), selected: member !== null })),
  )
}
function validateOwners(db: Database) {
  const conflict = query(
    db,
    `SELECT d.id,group_concat(t.id) FROM dev_group_member g
 JOIN inst_device d ON d.id=g.device_id JOIN serv_collector c ON c.farm_id=g.farm_id
 JOIN task_collector t ON t.collector_id=c.id AND t.device_group=g.device_group AND t.model_id=d.model_id
 WHERE c.enabled AND t.enabled AND NOT t.retired GROUP BY d.id HAVING count(*)>1 LIMIT 1`,
  )[0]
  if (conflict) throw Error('设备 ' + conflict[0] + ' 的采集任务冲突，涉及 ' + conflict[1])
}
function validateResourceContracts(db: Database) {
  if (versionOf(db) === '2.5.0') validateOwners(db)
  for (const [message, sql] of resourceContracts) {
    const statement =
      ['2.4.0', '2.5.0'].includes(versionOf(db)) && sql!.includes('c.delivery_mode')
        ? 'SELECT t.id FROM task_delivery t LEFT JOIN task_collector c ON c.id=t.collector_task_id AND c.collector_id=t.collector_id AND c.device_group=t.device_group WHERE c.id IS NULL LIMIT 1'
        : versionOf(db) === '2.5.0' && sql!.includes('d."group"=t.device_group')
          ? sql!
              .replace('FROM inst_device d', 'FROM dev_group_member d')
              .replace('d."group"=t.device_group', 'd.device_group=t.device_group')
          : sql!
    const bad = query(db, statement)[0]?.[0]
    if (bad !== undefined) throw Error(message + '：' + String(bad))
  }
  for (const [table, field, key] of [
    ['inst_device', 'protocol', 'id'],
    ['inst_sink', 'target_type', 'id'],
  ] as const) {
    const extensions = childTables[table]!
    const ownerKey = Object.keys(childKey[table]!)[0]!
    for (const [type, ext] of Object.entries(extensions)) {
      const bad = query(
        db,
        `SELECT p.${key} FROM ${table} p LEFT JOIN ${ext} e ON e.${ownerKey}=p.${key}
        WHERE (p.${field}=? AND e.${ownerKey} IS NULL) OR (p.${field}<>? AND e.${ownerKey} IS NOT NULL) LIMIT 1`,
        [type, type],
      )[0]?.[0]
      if (bad !== undefined) throw Error('协议扩展与主记录不一致：' + String(bad))
    }
  }
  if (versionOf(db) !== '1.0.0') {
    const owners = new Map<string, string>()
    const targets = query(
      db,
      `SELECT t.sink_service_id, i.target_type, i.hostname, i.ip, i.port, k.bootstrap_servers
      FROM task_delivery t JOIN serv_sink s ON s.id=t.sink_service_id JOIN inst_sink i ON i.id=t.sink_id
      LEFT JOIN inst_sink_ext_kafka k ON k.sink_id=i.id WHERE t.enabled=1 AND s.enabled=1 AND i.enabled=1`,
    )
    for (const [service, kind, host, ip, port, brokers] of targets) {
      let endpoints: string[]
      if (kind === 'kafka') {
        const values: unknown = JSON.parse(String(brokers))
        if (
          !Array.isArray(values) ||
          !values.length ||
          values.some((v) => typeof v !== 'string' || !v.trim())
        )
          throw Error('Kafka 输出缺少有效的 Broker 列表。')
        endpoints = values.map((v) => v.trim().toLowerCase())
      } else
        endpoints = [host, ip]
          .filter((v) => typeof v === 'string' && v.trim())
          .map((v) => String(v).trim().toLowerCase() + ':' + port)
      for (const endpoint of endpoints) {
        const key = String(kind) + ':' + endpoint
        const owner = owners.get(key)
        if (owner && owner !== service) throw Error('同一输出地址分配给多个分发服务：' + endpoint)
        owners.set(key, String(service))
      }
    }
  }
}
export async function validateForExport(file: Snapshot) {
  await openConfig(file.bytes)
  return withDb(file, (db) => validateResourceContracts(db))
}
function enabledFarms(db: Database) {
  return query(db, 'SELECT id,name FROM dev_farm WHERE enabled=1 ORDER BY id').map(
    ([id, name]) => ({ id: String(id), name: String(name) }),
  )
}
export async function hasDisabledFarm(file: Snapshot, id: string, name: string) {
  return withDb(
    file,
    (db) =>
      query(db, 'SELECT 1 FROM dev_farm WHERE id=? AND name=? AND enabled=0', [id, name]).length ===
      1,
  )
}
export async function refreshEnabledFarms(file: Snapshot) {
  return { ...file, farms: await withDb(file, (db) => enabledFarms(db)) }
}
export async function snapshot(db: Database, version: Version): Promise<Snapshot> {
  const inventory = readInventory(db)
  const farms = enabledFarms(db)
  const bytes = Uint8Array.from(db.export())
  if (bytes.length > 16 * 1024 * 1024) throw Error('草稿超过 16 MiB，原有配置库未被替换。')
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (x) =>
    x.toString(16).padStart(2, '0'),
  ).join('')
  return { hash, bytes, version, farms, inventory }
}
// Only identifiers from this fixed copy plan enter the SQL. Farm values are bound.
function copyFarmSettings(db: Database, source: string, id: string) {
  const owned = (table: string) => `SELECT id FROM ${table} WHERE farm_id=?1`
  const copy = (
    table: string,
    where: string,
    remap: string[] = [],
    overrides: Record<string, string> = {},
  ) => {
    const cols = query(db, 'PRAGMA table_info(' + quote(table) + ')').map((row) => String(row[1]))
    const values = cols.map((col) => {
      if (col === 'farm_id') return '?2'
      if (remap.includes(col)) return "?2 || ':' || " + quote(col)
      return overrides[col] ?? quote(col)
    })
    db.run(
      `INSERT INTO ${quote(table)} (${cols.map(quote)}) SELECT ${values} FROM ${quote(table)} WHERE ${where}`,
      [source, id],
    )
  }
  db.run(
    'UPDATE dev_farm SET description=(SELECT description FROM dev_farm WHERE id=?) WHERE id=?',
    [source, id],
  )
  copy('dev_group', 'farm_id=?1')
  copy('inst_device', 'farm_id=?1', ['id'])
  if (versionOf(db) === '2.5.0') copy('dev_group_member', 'farm_id=?1', ['device_id'])
  for (const type of ['ads', 'iec104', 'modbus'])
    copy('inst_dev_ext_' + type, `device_id IN (${owned('inst_device')})`, ['device_id'])
  // A second active owner of an output endpoint would violate the runtime contract.
  for (const service of [
    'collector',
    'commander',
    'data_generator',
    'gateway',
    'sink',
    'energy_manager',
  ])
    copy('serv_' + service, 'farm_id=?1', ['id'], { enabled: '0' })
  copy('serv_storage_farm', 'farm_id=?1')
  if (hasInventory(db)) {
    copy('inst_server_farm', 'farm_id=?1')
    copy('inst_dependency', `commander_id IN (${owned('serv_commander')})`, ['commander_id'])
  }
  for (const type of ['mode', 'policy', 'device', 'point'])
    copy('serv_energy_manager_' + type, `service_id IN (${owned('serv_energy_manager')})`, [
      'service_id',
      'device_id',
      'id',
    ])
  copy('task_gateway', `gateway_id IN (${owned('serv_gateway')})`, [
    'id',
    'gateway_id',
    'device_id',
  ])
  copy('task_commander', `commander_id IN (${owned('serv_commander')})`, [
    'id',
    'commander_id',
    'device_id',
    'gateway_task_id',
  ])
  copy('task_collector', `collector_id IN (${owned('serv_collector')})`, ['id', 'collector_id'])
  copy('task_data_generator', `generator_id IN (${owned('serv_data_generator')})`, [
    'id',
    'generator_id',
  ])
  // Gateway outputs point to farm-specific tasks. Other outputs are shared endpoints.
  const gatewayTasks = `SELECT id FROM task_gateway WHERE gateway_id IN (${owned('serv_gateway')})`
  const gatewayOutputs = `SELECT sink_id FROM inst_sink_ext_gateway WHERE gateway_id IN (${gatewayTasks})`
  copy('inst_sink', `id IN (${gatewayOutputs})`, ['id'])
  copy('inst_sink_ext_gateway', `gateway_id IN (${gatewayTasks})`, ['sink_id', 'gateway_id'])
  copy(
    'task_delivery',
    `sink_service_id IN (${owned('serv_sink')})`,
    ['id', 'sink_service_id', 'collector_id'],
    {
      ...(versionOf(db) === '2.5.0' || versionOf(db) === '2.4.0'
        ? { collector_task_id: "?2 || ':' || collector_task_id" }
        : {}),
      sink_id: `CASE WHEN sink_id IN (${gatewayOutputs}) THEN ?2 || ':' || sink_id ELSE sink_id END`,
    },
  )
}

export async function editInventory(file: Snapshot, farm: string, change: Change) {
  if (file.version === '1.0.0' || !file.farms.some((f) => f.id === farm))
    throw Error('请先选择 2.1.0 或 2.3.0 工作库中的风场。')
  return withDb(file, async (db) => {
    db.run('PRAGMA foreign_keys=ON; BEGIN')
    changeInventory(db, farm, change)
    basicIntegrity(db)
    validateResourceContracts(db)
    db.run('COMMIT')
    return snapshot(db, file.version)
  })
}

export async function appendFarm(
  file: Snapshot,
  source: string,
  id: string,
  name: string,
  basis: 'current' | 'blank',
) {
  if (file.version === '1.0.0') throw Error('新建风场需要 2.1.0 或 2.3.0 工作库。')
  return withDb(file, async (db) => {
    if (query(db, 'SELECT 1 FROM dev_farm WHERE id=?', [id]).length) throw Error('风场 ID 已存在。')
    if (basis === 'current' && !enabledFarms(db).some((f) => f.id === source))
      throw Error('请先选择当前风场。')
    db.run('PRAGMA foreign_keys=ON; BEGIN')
    db.run('INSERT INTO dev_farm(id,name,enabled) VALUES (?,?,1)', [id, name])
    if (basis === 'current') copyFarmSettings(db, source, id)
    basicIntegrity(db)
    validateResourceContracts(db)
    db.run('COMMIT')
    return snapshot(db, file.version)
  })
}

export async function openConfig(bytes: Uint8Array<ArrayBuffer>) {
  if (
    bytes.length > 16 * 1024 * 1024 ||
    new TextDecoder().decode(bytes.slice(0, 16)) !== 'SQLite format 3\0'
  )
    throw Error('请选择不超过 16 MiB 的完整 SQLite 文件。')
  const { Database } = await getEngine(),
    db = new Database(bytes)
  try {
    db.run('PRAGMA trusted_schema=OFF;PRAGMA query_only=ON')
    const tableDefinition = query(
      db,
      "SELECT type,sql FROM sqlite_schema WHERE name='meta_db_version'",
    )
    if (
      tableDefinition[0]?.[0] !== 'table' ||
      !/^CREATE TABLE\b/i.test(String(tableDefinition[0]?.[1]))
    )
      throw Error('缺少有效的配置库版本表。')
    const version = versionOf(db)
    const actual = schema(db)
    const candidates =
      version === '2.5.0'
        ? [graphSchema]
        : version === '2.4.0'
          ? [template23 + '\n' + taskSchema]
          : version === '2.3.0'
            ? [template23]
            : version === '2.1.0'
              ? [template21Pull, template21]
              : [template10]
    const recognized = candidates.some((ddl) => {
      const template = new Database()
      try {
        template.run(ddl)
        if (version === '2.1.0' && hasInventory(db)) template.run(infrastructureDDL)
        return same(actual, schema(template))
      } finally {
        template.close()
      }
    })
    if (!recognized) throw Error('结构与当前版本模板不一致，未替换原生草稿。')
    basicIntegrity(db)
    const result = await snapshot(db, version)
    const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (x) =>
      x.toString(16).padStart(2, '0'),
    ).join('')
    return { ...result, bytes, hash }
  } finally {
    db.close()
  }
}
export async function withDb<T>(file: Snapshot, action: (db: Database) => T | Promise<T>) {
  const { Database } = await getEngine(),
    db = new Database(file.bytes)
  try {
    return await action(db)
  } finally {
    db.close()
  }
}
export function tableColumns(db: Database, table: Table): Column[] {
  if (!allowed(table)) throw Error('不支持的配置表。')
  const links = query(db, 'PRAGMA foreign_key_list(' + quote(table) + ')')
  const groups = new Map<Value, number>()
  links.forEach(([id]) => groups.set(id!, (groups.get(id!) ?? 0) + 1))
  const refs = Object.fromEntries(
    links
      .filter(([id, , t, , key]) => groups.get(id!) === 1 && t && key)
      .map(([, , t, col, key]) => [String(col), [String(t), String(key)] as [string, string]]),
  )
  return query(db, 'PRAGMA table_info(' + quote(table) + ')').map(
    ([, name, type, required, def, key]) => ({
      name: String(name),
      type: String(type),
      required: required === 1 || Number(key) > 0,
      defaultSql: def === null ? null : String(def),
      key: Number(key),
      reference:
        (table === 'inst_device' && name === 'group') ||
        ((table === 'task_collector' || table === 'task_delivery') && name === 'device_group')
          ? ['dev_group', 'group']
          : table === 'pt_point' && name === 'raw_dtype'
            ? ['meta_protocol_datatype', 'raw_dtype']
            : table === 'inst_sink_ext_gateway' && name === 'gateway_id'
              ? ['task_gateway', 'id']
              : refs[String(name)],
    }),
  )
}
const parents: Partial<Record<Table, [string, string]>> = {
  task_collector: ['serv_collector', 'collector_id'],
  task_delivery: ['serv_sink', 'sink_service_id'],
  task_gateway: ['serv_gateway', 'gateway_id'],
  task_commander: ['serv_commander', 'commander_id'],
  task_data_generator: ['serv_data_generator', 'generator_id'],
  serv_energy_manager_mode: ['serv_energy_manager', 'service_id'],
  serv_energy_manager_policy: ['serv_energy_manager', 'service_id'],
  serv_energy_manager_device: ['serv_energy_manager', 'service_id'],
  serv_energy_manager_point: ['serv_energy_manager', 'service_id'],
}
function tableScope(columns: Column[], table: Table, farm: string) {
  const scope = parents[table]
  const filters: string[] = []
  const args: Value[] = []
  if (columns.some((c) => c.name === 'farm_id')) {
    filters.push('farm_id=?')
    args.push(farm)
  } else if (scope) {
    filters.push(quote(scope[1]) + ' IN (SELECT id FROM ' + quote(scope[0]) + ' WHERE farm_id=?)')
    args.push(farm)
  }
  return { filters, args }
}

const facetValue = (name: string) => 'COALESCE(CAST(' + quote(name) + " AS TEXT), '')"

export function getTableFacets(file: Snapshot, table: Table, farm: string, fields: string[]) {
  return withDb(file, (db) => {
    const columns = tableColumns(db, table)
    const { filters, args } = tableScope(columns, table, farm)
    const from = ' FROM ' + quote(table) + (filters.length ? ' WHERE ' + filters.join(' AND ') : '')
    return Object.fromEntries(
      fields
        .filter((field) => columns.some((c) => c.name === field && c.type !== 'BLOB'))
        .map((field) => [
          field,
          query(db, 'SELECT DISTINCT ' + facetValue(field) + from, args).map(([value]) =>
            String(value),
          ),
        ]),
    )
  })
}
export async function getTable(
  file: Snapshot,
  table: Table,
  farm: string,
  search: string,
  page: number,
  pageSize = 40,
  view: TableView = {},
) {
  return withDb(file, (db) => {
    const columns = tableColumns(db, table)
    if (!columns.length) throw Error('当前 SQLite 版本不包含此表。')
    const { filters, args } = tableScope(columns, table, farm)
    const scoped = filters.length > 0
    for (const [field, values] of Object.entries(view.filters ?? {})) {
      if (!values.length || !columns.some((c) => c.name === field && c.type !== 'BLOB')) continue
      filters.push(facetValue(field) + ' IN (SELECT value FROM json_each(?))')
      args.push(JSON.stringify(values))
    }
    if (search) {
      const pat = '%' + search.replace(/[\\%_]/g, (x) => '\\' + x) + '%'
      const cols = columns.filter((c) => c.type !== 'BLOB')
      if (cols.length) {
        filters.push(
          '(' +
            cols.map((c) => 'CAST(' + quote(c.name) + " AS TEXT) LIKE ? ESCAPE '\\'").join(' OR ') +
            ')',
        )
        args.push(...cols.map(() => pat))
      }
    }
    const where = filters.length ? ' WHERE ' + filters.join(' AND ') : '',
      from = ' FROM ' + quote(table) + where
    const total = Number(query(db, 'SELECT count(*)' + from, args)[0]?.[0])
    const sorted = columns.filter((c) => c.key).sort((a, b) => a.key - b.key)
    const sort =
      table === 'meta_iec104_type' || table === 'meta_iec104_cot'
        ? ['code']
        : sorted.map((c) => c.name)
    const order = sort.map(quote)
    const custom = view.sort
    if (custom?.order && columns.some((c) => c.name === custom.prop)) {
      const column = quote(custom.prop)
      order.unshift(column + (custom.order === 'descending' ? ' DESC' : ' ASC'))
    }
    const limit = Math.min(100, Math.max(1, Math.trunc(pageSize)))
    const data = rows(
      db,
      'SELECT *' +
        from +
        (order.length ? ' ORDER BY ' + order.join(',') : '') +
        ' LIMIT ? OFFSET ?',
      [...args, limit, Math.max(page - 1, 0) * limit],
    )
    return { columns, data, total, scoped }
  })
}
export type GraphDictionaryData = Partial<Record<GraphDictionaryTable, Row[]>>
/** Read named ordinary tables from a previously accepted compatible DB, never its views/triggers. */
export async function readGraphDictionary(
  bytes: Uint8Array,
  selected?: readonly GraphDictionaryTable[],
): Promise<GraphDictionaryData> {
  const { Database } = await getEngine()
  const db = new Database(bytes)
  try {
    db.run('PRAGMA trusted_schema=OFF; PRAGMA query_only=ON')
    const objects = schema(db)
    const result: GraphDictionaryData = {}
    for (const [key, columns] of Object.entries(graphDictionaryFields)) {
      if (selected && !selected.some((table) => table === key)) continue
      if (
        !objects.some(
          ([kind, name, , ddl]) =>
            kind === 'table' && name === key && /^CREATE TABLE\b/i.test(String(ddl)),
        )
      )
        continue
      const physical = query(db, 'PRAGMA table_xinfo(' + quote(key) + ')')
      if (
        !columns.every((name) => physical.some((column) => column[1] === name && column[6] === 0))
      )
        continue
      const found = rows(
        db,
        'SELECT ' +
          columns.map(quote).join(',') +
          ' FROM ' +
          quote(key) +
          ' ORDER BY ' +
          columns.slice(0, 2).map(quote).join(',') +
          ' LIMIT 4501',
      )
      if (
        found.length <= 4500 &&
        found.every((row) =>
          Object.values(row).every(
            (value) =>
              value === null ||
              typeof value === 'number' ||
              (typeof value === 'string' && value.length <= 4096),
          ),
        )
      )
        result[key as GraphDictionaryTable] = found
    }
    return result
  } finally {
    db.close()
  }
}
export function valueText(value: Value | undefined) {
  if (value instanceof Uint8Array)
    return Array.from(value, (b) => b.toString(16).padStart(2, '0')).join('')
  return value === null || value === undefined ? '' : String(value)
}
function encode(col: Column, value: string | null): Value {
  if (value === null || value.trim() === '') return null
  if (col.type === 'INTEGER' || col.type === 'REAL') {
    const n = Number(value)
    if (!Number.isFinite(n) || (col.type === 'INTEGER' && !Number.isSafeInteger(n)))
      throw Error(col.name + ' 的数字格式不正确。')
    return n
  }
  if (col.type === 'BLOB') {
    if (!/^(?:[0-9a-fA-F]{2})+$/.test(value)) throw Error(col.name + ' 必须为十六进制二进制数据。')
    return Uint8Array.from(value.match(/../g)!, (b) => parseInt(b, 16))
  }
  return value
}
function keyWhere(cols: Column[], input: Input) {
  const keys = cols.filter((c) => c.key)
  if (!keys.length) throw Error('缺少记录主键。')
  return {
    where: keys.map((c) => quote(c.name) + ' IS ?').join(' AND '),
    args: keys.map((c) => encode(c, input[c.name] ?? null)),
  }
}
function updateRow(db: Database, table: Table, input: Input, current?: Input) {
  const cols = tableColumns(db, table)
  if (table === 'task_collector' && cols.some((c) => c.name === 'point_snapshot')) {
    input = { ...input }
    delete input.point_snapshot
    if (!current) {
      const pinned = query(
        db,
        'SELECT hex(point_snapshot) FROM task_collector WHERE model_id=? AND NOT retired LIMIT 1',
        [input.model_id ?? null],
      )[0]?.[0]
      if (!pinned) throw Error('当前型号尚无冻结点表，请先通过配置服务发布采集定义。')
      input.point_snapshot = String(pinned)
    }
  }
  let chosen = cols.filter(
    (c) =>
      Object.prototype.hasOwnProperty.call(input, c.name) &&
      (!current || !c.key) &&
      (current || input[c.name] !== '' || c.defaultSql === null),
  )
  const match = current && keyWhere(cols, current)
  if (match) {
    const old = rows(db, 'SELECT * FROM ' + quote(table) + ' WHERE ' + match.where, match.args)[0]
    if (!old) throw Error('记录已不存在，请重新打开。')
    chosen = chosen.filter((c) => !same(encode(c, input[c.name] ?? null), old[c.name]))
  }
  const args = chosen.map((c) => encode(c, input[c.name] ?? null))
  chosen.forEach((c, i) => {
    if (c.required && args[i] === null) throw Error(c.name + ' 为必填项。')
  })
  if (match) {
    if (!chosen.length) return
    db.run(
      'UPDATE ' +
        quote(table) +
        ' SET ' +
        chosen.map((c) => quote(c.name) + '=?').join(',') +
        ' WHERE ' +
        match.where,
      [...args, ...match.args],
    )
  } else {
    db.run(
      chosen.length
        ? 'INSERT INTO ' +
            quote(table) +
            ' (' +
            chosen.map((c) => quote(c.name)).join(',') +
            ') VALUES (' +
            chosen.map(() => '?').join(',') +
            ')'
        : 'INSERT INTO ' + quote(table) + ' DEFAULT VALUES',
      args,
    )
  }
}
function selectedChild(table: Table, input: Input) {
  return childTables[table]?.[input['protocol'] ?? input['target_type'] ?? '']
}
function childIdentity(table: Table, input: Input) {
  return Object.fromEntries(
    Object.entries(childKey[table] ?? {}).map(([k, v]) => [k, input[v] ?? null]),
  )
}
const rowInput = (row: Row): Input =>
  Object.fromEntries(
    Object.entries(row).map(([key, value]) => [key, value === null ? null : valueText(value)]),
  )

// The release schema disallows in-place changes to points and referenced protocol
// extensions. Replace the complete definition and reattach its links within the
// caller's transaction so every original trigger and foreign-key check still runs.
function replacePoint(db: Database, current: Input, input: Input, address?: Input): Input {
  const pointCols = tableColumns(db, 'pt_point')
  const match = keyWhere(pointCols, current)
  const oldPoint = rows(db, 'SELECT * FROM pt_point WHERE ' + match.where, match.args)[0]
  if (!oldPoint) throw Error('测点已不存在，请重新打开。')
  const original = rowInput(oldPoint)
  const next = { ...original, ...input }
  if (next.protocol !== original.protocol) throw Error('已有记录不能直接切换协议。')
  const child = selectedChild('pt_point', original)
  if (!child || !address) throw Error('请填写对应协议的地址配置。')
  const oldKeys = childIdentity('pt_point', original)
  const linkedWhere = ' WHERE point_name IS ? AND point_set_id IS ?'
  const linkedArgs = [oldKeys.point_name ?? null, oldKeys.point_set_id ?? null]
  const childMatch = keyWhere(tableColumns(db, child), oldKeys)
  const oldChild = rows(
    db,
    'SELECT * FROM ' + quote(child) + ' WHERE ' + childMatch.where,
    childMatch.args,
  )[0]
  const newKeys = childIdentity('pt_point', next)
  const nextChild = { ...(oldChild ? rowInput(oldChild) : {}), ...address, ...newKeys }
  const changed = (cols: Column[], values: Input, old: Row) =>
    cols.some(
      (col) =>
        Object.prototype.hasOwnProperty.call(values, col.name) &&
        !same(encode(col, values[col.name] ?? null), old[col.name]),
    )
  if (
    oldChild &&
    !changed(pointCols, next, oldPoint) &&
    !changed(tableColumns(db, child), nextChild, oldChild)
  )
    return next
  const restore = (['pt_member', 'pt_point_group'] as const).map((table) => ({
    table,
    records: rows(db, 'SELECT * FROM ' + quote(table) + linkedWhere, linkedArgs),
  }))
  for (const { table } of restore) db.run('DELETE FROM ' + quote(table) + linkedWhere, linkedArgs)
  db.run('DELETE FROM ' + quote(child) + ' WHERE ' + childMatch.where, childMatch.args)
  db.run('DELETE FROM pt_point WHERE ' + match.where, match.args)
  updateRow(db, 'pt_point', next)
  updateRow(db, child, nextChild)
  for (const { table, records } of restore)
    for (const record of records) updateRow(db, table, { ...rowInput(record), ...newKeys })
  return next
}
export async function related(file: Snapshot, table: Table, input: Input, carried: boolean) {
  return withDb(file, (db) => {
    const child = selectedChild(table, input)
    if (!child) return undefined
    const keys = childIdentity(table, input),
      columns = tableColumns(db, child)
    const match = keyWhere(columns, keys)
    const previous = carried
      ? rows(db, 'SELECT * FROM ' + quote(child) + ' WHERE ' + match.where, match.args)[0]
      : undefined
    return {
      table: child,
      columns: columns.filter((c) => !Object.prototype.hasOwnProperty.call(keys, c.name)),
      previous,
    }
  })
}
export async function getDeviceModelChoices(file: Snapshot) {
  return withDb(file, (db) =>
    query(
      db,
      'SELECT m.id, t.protocol FROM dev_model m JOIN pt_table t ON t.name=m.point_table_name ORDER BY m.id',
    ).map(([id, protocol]) => ({ id: String(id), protocol: String(protocol) })),
  )
}
export async function getDeliveryCollectorPairs(file: Snapshot, farm: string) {
  return withDb(file, (db) =>
    query(
      db,
      'SELECT DISTINCT t.collector_id, t.device_group,t.id,t.interval_ms FROM task_collector t ' +
        'JOIN serv_collector c ON c.id=t.collector_id WHERE c.farm_id=? ' +
        (file.version === '2.4.0' || file.version === '2.5.0' ? 'AND NOT t.retired ' : '') +
        'ORDER BY t.collector_id, t.device_group',
      [farm],
    ).map(([collector, group, id, interval]) => ({
      ...(file.version === '2.5.0' ? { intervalMs: Number(interval) } : {}),
      collector: String(collector),
      group: String(group),
      id: String(id),
    })),
  )
}
export function getDeliveryOutputs(file: Snapshot, farm: string) {
  return withDb(file, (db) =>
    query(
      db,
      `SELECT i.id, i.target_type, g.farm_id
      FROM inst_sink i
      LEFT JOIN inst_sink_ext_gateway e ON e.sink_id=i.id
      LEFT JOIN task_gateway t ON t.id=e.gateway_id
      LEFT JOIN serv_gateway g ON g.id=t.gateway_id
      WHERE i.target_type<>'gateway' OR g.farm_id=?
      ORDER BY i.id`,
      [farm],
    ).map(
      ([id, kind]) =>
        ({ id: String(id), mode: kind === 'kafka' ? 'reliable' : 'realtime' }) as const,
    ),
  )
}
export function getUnitSymbols(file: Snapshot) {
  return withDb(file, (db) =>
    Object.fromEntries(
      query(db, 'SELECT unit, symbol FROM meta_unit ORDER BY unit')
        .filter(([, symbol]) => typeof symbol === 'string' && !!symbol.trim())
        .map(([unit, symbol]) => [String(unit), String(symbol)]),
    ),
  )
}
export async function getOptions(
  file: Snapshot,
  refs: [string, string][],
  farm: string,
  protocol?: string,
) {
  return withDb(file, (db) =>
    Object.fromEntries(
      refs
        .filter(([table]) => allowed(table))
        .map(([table, key]) => {
          const cols = tableColumns(db, table as Table)
          if (!cols.some((c) => c.name === key)) return [table + '.' + key, []]
          const filtered = cols.some((c) => c.name === 'farm_id')
          const gatewayTask = table === 'task_gateway' && !!farm
          const rawType = !!protocol && table === 'meta_protocol_datatype' && key === 'raw_dtype'
          const filters = [
            ...(filtered ? ['farm_id=?'] : []),
            ...(gatewayTask ? ['gateway_id IN (SELECT id FROM serv_gateway WHERE farm_id=?)'] : []),
            ...(rawType ? ['protocol=?'] : []),
          ]
          return [
            table + '.' + key,
            query(
              db,
              'SELECT DISTINCT ' +
                quote(key) +
                ' FROM ' +
                quote(table) +
                (filters.length ? ' WHERE ' + filters.join(' AND ') : '') +
                ' ORDER BY ' +
                quote(key) +
                ' LIMIT 3000',
              [...(filtered || gatewayTask ? [farm] : []), ...(rawType ? [protocol] : [])],
            ).map((row) => valueText(row[0])),
          ]
        }),
    ),
  )
}
export type Edit = {
  table: Table
  input: Input
  current?: Input
  child?: Input
  modelFarm?: string
  members?: PointIdentity[]
  deviceGroups?: string[]
  pointGroups?: string[]
  remove?: boolean
}
export async function editConfig(file: Snapshot, edit: Edit) {
  const { table, input, current } = edit
  if (
    !allowed(table) ||
    readonlyTables.has(table) ||
    Object.values(childTables).some((x) => Object.values(x).includes(table))
  )
    throw Error('此表不可独立编辑。')
  return withDb(file, async (db) => {
    db.run('PRAGMA foreign_keys=ON;BEGIN')
    const child = selectedChild(table, current ?? input),
      oldKeys = childIdentity(table, current ?? input)
    const before = Number(query(db, 'SELECT total_changes()')[0]?.[0])
    try {
      const relationships = watchedRelationships(db, table)
      if (edit.remove && current) {
        if (child) {
          const match = keyWhere(tableColumns(db, child), oldKeys)
          db.run('DELETE FROM ' + quote(child) + ' WHERE ' + match.where, match.args)
        }
        if (table === 'pt_table' || table === 'pt_group') saveMembers(db, table, current, [])
        const match = keyWhere(tableColumns(db, table), current)
        db.run('DELETE FROM ' + quote(table) + ' WHERE ' + match.where, match.args)
      } else {
        const constrainedKey = table === 'inst_sink' ? 'target_type' : 'protocol'
        if (current && childTables[table] && input[constrainedKey] !== current[constrainedKey])
          throw Error('已有记录不能直接切换协议或输出类型。')
        const nextPoint =
          table === 'pt_point' && current ? replacePoint(db, current, input, edit.child) : undefined
        if (!nextPoint) {
          updateRow(db, table, input, current)
          if (child) {
            if (!edit.child) throw Error('请填写对应协议或输出类型的扩展配置。')
            const childMatch = keyWhere(tableColumns(db, child), oldKeys)
            const existing =
              query(
                db,
                'SELECT 1 FROM ' + quote(child) + ' WHERE ' + childMatch.where,
                childMatch.args,
              ).length !== 0
            updateRow(db, child, { ...edit.child, ...oldKeys }, existing ? oldKeys : undefined)
          }
        }
        if (table === 'dev_model' && !current && edit.modelFarm)
          db.run(
            'INSERT INTO dev_group ("group",description,farm_id) VALUES (?,?,?) ON CONFLICT(farm_id,"group") DO NOTHING',
            [
              modelGroupName(input.id ?? ''),
              '设备型号：' + (input.name ?? input.id),
              edit.modelFarm,
            ],
          )
        if (edit.members && (table === 'pt_table' || table === 'pt_group'))
          saveMembers(db, table, current ?? input, edit.members)
        if (table === 'inst_device' && edit.deviceGroups && file.version === '2.5.0') {
          const id = input.id ?? current?.id ?? ''
          db.run('DELETE FROM dev_group_member WHERE device_id=?', [id])
          for (const group of edit.deviceGroups)
            db.run(
              'INSERT INTO dev_group_member(farm_id,device_id,device_group) SELECT farm_id,id,? FROM inst_device WHERE id=?',
              [group, id],
            )
        }
        if (table === 'pt_point' && edit.pointGroups)
          savePointGroups(db, nextPoint ?? current ?? input, edit.pointGroups)
      }
      if (Number(query(db, 'SELECT total_changes()')[0]?.[0]) === before) {
        db.run('ROLLBACK')
        return file
      }
      if (file.version === '2.5.0') validateOwners(db)
      for (const rule of relationships) {
        const target =
          edit.remove || rule.recordTable !== table ? undefined : (input.id ?? current?.id)
        const invalid = rule.read().find((id) => id === target || !rule.before.has(id))
        if (invalid !== undefined) throw Error(rule.message + '：' + invalid)
      }
      basicIntegrity(db)
      if (file.version === '1.0.0')
        db.run('UPDATE meta_config_revision SET revision=revision+1 WHERE singleton=1')
      db.run('COMMIT')
      return await snapshot(db, file.version)
    } catch (error) {
      try {
        db.run('ROLLBACK')
      } catch {
        /* already rolled back by SQLite */
      }
      throw error
    }
  })
}

export type PointIdentity = [name: string, set: string]

export type PointBatchPatch = {
  set?: string
  groups?: { mode: 'add' | 'remove' | 'replace'; values: readonly string[] }
}

function movePointSet(db: Database, name: string, from: string, to: string, child: Table) {
  // Create the new identity first, move the links through the normal triggers,
  // then delete the old identity. INSERT SELECT preserves inherited NULL/empty/raw values.
  function copy(table: Table, nameKey: string, setKey: string) {
    const columns = tableColumns(db, table).map(({ name }) => name)
    db.run(
      'INSERT INTO ' +
        quote(table) +
        ' (' +
        columns.map(quote).join(',') +
        ') SELECT ' +
        columns.map((column) => (column === setKey ? '?' : quote(column))).join(',') +
        ' FROM ' +
        quote(table) +
        ' WHERE ' +
        quote(nameKey) +
        '=? AND ' +
        quote(setKey) +
        '=?',
      [to, name, from],
    )
    if (Number(query(db, 'SELECT changes()')[0]?.[0]) !== 1)
      throw Error('测点缺少原有协议地址，未修改：' + name + ' · ' + from)
  }
  copy('pt_point', 'name', 'set_id')
  copy(child, 'point_name', 'point_set_id')
  for (const table of ['pt_member', 'pt_point_group'])
    db.run('UPDATE ' + quote(table) + ' SET point_set_id=? WHERE point_name=? AND point_set_id=?', [
      to,
      name,
      from,
    ])
  db.run('DELETE FROM ' + quote(child) + ' WHERE point_name=? AND point_set_id=?', [name, from])
  db.run('DELETE FROM pt_point WHERE name=? AND set_id=?', [name, from])
}

export function editPointBatch(
  file: Snapshot,
  identities: readonly PointIdentity[],
  patch: PointBatchPatch,
) {
  if (!identities.length || (patch.set === undefined && !patch.groups)) return Promise.resolve(file)
  return withDb(file, async (db) => {
    db.run('PRAGMA foreign_keys=ON;BEGIN')
    try {
      if (
        patch.set !== undefined &&
        !query(db, 'SELECT 1 FROM pt_set WHERE id=?', [patch.set]).length
      )
        throw Error('目标测点集不存在，请重新选择。')
      const groups = patch.groups && new Set(patch.groups.values)
      if (groups)
        for (const group of groups)
          if (!query(db, 'SELECT 1 FROM pt_group WHERE "group"=?', [group]).length)
            throw Error('测点分组不存在：' + group)
      const before = Number(query(db, 'SELECT total_changes()')[0]?.[0])
      const seen = new Set<string>()
      for (const [name, from] of identities) {
        const key = JSON.stringify([name, from])
        if (seen.has(key)) continue
        seen.add(key)
        const point = query(db, 'SELECT protocol FROM pt_point WHERE name=? AND set_id=?', [
          name,
          from,
        ])[0]
        if (!point) throw Error('测点已不存在，请重新勾选：' + name + ' · ' + from)
        const to = patch.set ?? from
        if (to !== from) {
          if (query(db, 'SELECT 1 FROM pt_point WHERE name=? AND set_id=?', [name, to]).length)
            throw Error('目标测点集已有同名测点：' + name + ' · ' + to)
          const child = selectedChild('pt_point', { protocol: String(point[0]) })
          if (!child) throw Error('测点没有支持的协议类型：' + name)
          movePointSet(db, name, from, to, child)
        }
        if (patch.groups && groups) {
          const identity = { name, set_id: to }
          const existing = storedPointGroups(db, identity)
          const next =
            patch.groups.mode === 'replace'
              ? [...groups]
              : patch.groups.mode === 'remove'
                ? existing.filter((group) => !groups.has(group))
                : [...new Set([...existing, ...groups])]
          savePointGroups(db, identity, next)
        }
      }
      if (Number(query(db, 'SELECT total_changes()')[0]?.[0]) === before) {
        db.run('ROLLBACK')
        return file
      }
      basicIntegrity(db)
      if (file.version === '1.0.0')
        db.run('UPDATE meta_config_revision SET revision=revision+1 WHERE singleton=1')
      db.run('COMMIT')
      return await snapshot(db, file.version)
    } catch (error) {
      try {
        db.run('ROLLBACK')
      } catch {
        /* already rolled back */
      }
      throw error
    }
  })
}

type OwnerTable = 'pt_table' | 'pt_group'
function memberTarget(table: OwnerTable, row: Input) {
  return table === 'pt_table'
    ? { table: 'pt_member', column: 'table_name', value: row.name ?? '' }
    : { table: 'pt_point_group', column: 'group', value: row.group ?? '' }
}
function storedMembers(db: Database, table: OwnerTable, row: Input): PointIdentity[] {
  const target = memberTarget(table, row)
  return query(
    db,
    'SELECT point_name,point_set_id FROM ' +
      quote(target.table) +
      ' WHERE ' +
      quote(target.column) +
      '=? ORDER BY point_name,point_set_id',
    [target.value],
  ).map(([name, set]) => [String(name), String(set)])
}
function saveMembers(db: Database, table: OwnerTable, row: Input, members: PointIdentity[]) {
  const target = memberTarget(table, row)
  const old = storedMembers(db, table, row)
  const existing = new Set(old.map((v) => JSON.stringify(v)))
  const wanted = new Map(members.map((v) => [JSON.stringify(v), v]))
  for (const pair of old)
    if (!wanted.has(JSON.stringify(pair)))
      db.run(
        'DELETE FROM ' +
          quote(target.table) +
          ' WHERE ' +
          quote(target.column) +
          '=? AND point_name=? AND point_set_id=?',
        [target.value, ...pair],
      )
  for (const [key, pair] of wanted)
    if (!existing.has(key))
      db.run(
        'INSERT INTO ' +
          quote(target.table) +
          ' (' +
          quote(target.column) +
          ',point_name,point_set_id) VALUES (?,?,?)',
        [target.value, ...pair],
      )
}
export function getMembership(file: Snapshot, table: OwnerTable, row: Input, carried: boolean) {
  return withDb(file, (db) => ({
    selected: carried ? storedMembers(db, table, row).map((v) => JSON.stringify(v)) : [],
    options: query(
      db,
      'SELECT p.name,p.set_id,s.name,p.protocol FROM pt_point p JOIN pt_set s ON p.set_id=s.id ORDER BY p.name,p.set_id',
    ).map(([name, set, label, protocol]) => ({
      value: JSON.stringify([name, set]),
      label: String(name) + ' · ' + String(label) + ' (' + String(set) + ')',
      protocol: String(protocol),
    })),
  }))
}
function storedPointGroups(db: Database, row: Input): string[] {
  return query(
    db,
    'SELECT "group" FROM pt_point_group WHERE point_name=? AND point_set_id=? ORDER BY "group"',
    [row.name ?? '', row.set_id ?? ''],
  ).map(([name]) => String(name))
}
function savePointGroups(db: Database, row: Input, groups: readonly string[]) {
  const before = new Set(storedPointGroups(db, row))
  const after = new Set(groups)
  const point = [row.name ?? '', row.set_id ?? '']
  for (const group of before)
    if (!after.has(group))
      db.run('DELETE FROM pt_point_group WHERE point_name=? AND point_set_id=? AND "group"=?', [
        ...point,
        group,
      ])
  for (const group of after)
    if (!before.has(group))
      db.run('INSERT INTO pt_point_group (point_name, point_set_id, "group") VALUES (?, ?, ?)', [
        ...point,
        group,
      ])
}
export function getPointGroups(file: Snapshot, point?: Input) {
  return withDb(file, (db) => ({
    selected: point ? storedPointGroups(db, point) : [],
    options: query(db, 'SELECT "group" FROM pt_group ORDER BY "group"').map(([group]) => ({
      label: String(group),
      value: String(group),
    })),
  }))
}
export function pointAttached(file: Snapshot, row: Input) {
  return withDb(
    file,
    (db) =>
      !!query(db, 'SELECT 1 FROM pt_member WHERE point_name=? AND point_set_id=? LIMIT 1', [
        row.name ?? '',
        row.set_id ?? '',
      ]).length,
  )
}
export function getModelProtocol(file: Snapshot, model: string) {
  return withDb(file, (db) =>
    valueText(
      query(
        db,
        'SELECT t.protocol FROM dev_model m JOIN pt_table t ON t.name=m.point_table_name WHERE m.id=?',
        [model],
      )[0]?.[0],
    ),
  )
}
export function getConfigCounts(file: Snapshot, tables: readonly Table[], farm: string) {
  return withDb(file, (db) =>
    Object.fromEntries(
      [...new Set(tables)].map((table) => {
        const { filters, args } = tableScope(tableColumns(db, table), table, farm)
        const where = filters.length ? ' WHERE ' + filters.join(' AND ') : ''
        return [
          table,
          Number(query(db, 'SELECT count(*) FROM ' + quote(table) + where, args)[0]?.[0]),
        ]
      }),
    ),
  )
}

// Use the same service ownership as the editable task table and the DB's effective flags.
export function taskBindings(file: Snapshot, table: Table | 'task_evaluation', farm: string) {
  if (table === 'task_evaluation')
    return withDb(file, (db) =>
      rows(
        db,
        `SELECT t.id,t.enabled,s.enabled AS service_enabled,f.enabled AS farm_enabled,
          t.enabled AND s.enabled AND f.enabled AS effective_enabled,s.id AS service_id,s.hostname
         FROM task_evaluation t JOIN serv_energy_evaluator s ON s.id=t.service_id
         JOIN dev_farm f ON f.id=s.farm_id WHERE f.id=?`,
        [farm],
      ),
    )
  const owner = parents[table]
  if (!owner || !table.startsWith('task_')) throw Error('未知任务表')
  const [service, field] = owner
  return withDb(file, (db) =>
    rows(
      db,
      `SELECT t.id, t.enabled, t.effective_enabled, t.service_enabled, t.farm_enabled,
 s.id AS service_id,s.hostname FROM ${quote(table + '_view')} t
 JOIN ${quote(service)} s ON s.id=t.${quote(field)} WHERE t.farm_id=?`,
      [farm],
    ),
  )
}

// 仅供隔离预览初始化。顺序满足扩展触发器，量和单位的循环引用延迟至提交。
const copyOrder = `
dev_farm inst_broker inst_server inst_sink meta_datatype meta_iec104_cot meta_iec104_type
meta_protocol meta_quantity pt_group pt_set serv_configuration dev_group inst_infrastructure
inst_server_farm inst_sink_ext_gateway inst_sink_ext_kafka inst_sink_ext_modbus inst_sink_ext_redis
meta_protocol_datatype meta_unit pt_table serv_collector serv_commander serv_data_generator
serv_energy_manager serv_gateway serv_sink dev_model pt_business_point serv_energy_manager_mode
serv_storage task_collector task_data_generator task_delivery inst_dependency inst_device pt_point
serv_energy_manager_policy serv_storage_farm inst_dev_ext_ads inst_dev_ext_iec104 inst_dev_ext_modbus
pt_point_ext_ads pt_point_ext_iec104 pt_point_ext_modbus pt_point_group serv_energy_manager_device
serv_energy_manager_point task_gateway pt_member task_commander
`
  .trim()
  .split(/\s+/)
export async function previewDatabase(file: Snapshot) {
  if (file.version === '2.3.0' || file.version === '2.4.0' || file.version === '2.5.0') return file
  if (file.version !== '2.1.0') throw Error('预览初始化需要 2.1.0 或 2.3.0 部署库。')
  return withDb(file, async (source) => {
    source.run('PRAGMA query_only=ON')
    const { Database } = await getEngine()
    const target = new Database()
    try {
      target.run(template23)
      target.run(
        "PRAGMA foreign_keys=ON; BEGIN; PRAGMA defer_foreign_keys=ON; INSERT INTO meta_db_version(version) VALUES ('2.3.0')",
      )
      const existing = new Set(
        query(
          source,
          "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT GLOB 'sqlite_*' AND name<>'meta_db_version'",
        ).map((r) => String(r[0])),
      )
      const projections = new Map<string, string>()
      for (const name of copyOrder) {
        if (!existing.delete(name)) continue
        const table = quote(name)
        const cols = query(source, 'PRAGMA table_info(' + table + ')').map((r) =>
          quote(String(r[1])),
        )
        const projection =
          'SELECT ' + cols.join(',') + ' FROM ' + table + ' ORDER BY ' + cols.join(',')
        projections.set(name, projection)
        const stmt = target.prepare(
          'INSERT INTO ' +
            table +
            ' (' +
            cols.join(',') +
            ') VALUES (' +
            cols.map(() => '?').join(',') +
            ')',
        )
        try {
          for (const row of query(source, projection)) stmt.run(row)
        } finally {
          stmt.free()
        }
      }
      if (existing.size) throw Error('部署库存在未复制表。')
      for (const [name, sql] of projections)
        if (!same(query(source, sql), query(target, sql))) throw Error('预览库记录不一致：' + name)
      basicIntegrity(target)
      validateResourceContracts(target)
      target.run('COMMIT')
      const result = await snapshot(target, '2.3.0')
      return await openConfig(result.bytes)
    } finally {
      target.close()
    }
  })
}

type Fields = Record<string, string | number | null>
export type ProjectChange = {
  kind: string
  action: 'create' | 'update' | 'delete'
  key: Fields
  values?: Fields
}
const dependencyKeys = ['broker_id', 'sink_id', 'storage_id', 'commander_id']
function model(db: Database, kind: string) {
  const name = copyOrder.find((t) => t === kind)
  if (!name || readonlyTables.has(name as Table)) throw Error('不允许修改该资源。')
  const table = quote(name)
  const cols = query(db, 'PRAGMA table_info(' + table + ')')
  const types = new Map(cols.map((c) => [String(c[1]), String(c[2])]))
  const pk = cols
    .filter((c) => c[5])
    .sort((a, b) => Number(a[5]) - Number(b[5]))
    .map((c) => String(c[1]))
  const keys = (row: Fields) =>
    name === 'inst_dependency' ? dependencyKeys.filter((k) => row[k] != null) : pk
  return { table, types, keys }
}
function plain(row: Row): Fields {
  return Object.fromEntries(
    Object.entries(row).map(([k, v]) => [k, v instanceof Uint8Array ? valueText(v) : v]),
  )
}
// 同一次编辑可能同时变更测点、扩展、成员及分组。按完整业务键整批提交。
export async function projectChanges(before: Snapshot, after: Snapshot) {
  if (before.version !== after.version) throw Error('编辑不能改变库结构。')
  return withDb(before, (old) =>
    withDb(after, (next) => {
      const creates: ProjectChange[] = [],
        updates: ProjectChange[] = [],
        deletes: ProjectChange[] = []
      for (const kind of copyOrder) {
        if (readonlyTables.has(kind as Table)) continue
        const { table, types, keys } = model(old, kind)
        if (!types.size) continue
        function split(row: Row) {
          const data = plain(row)
          const fields = keys(data)
          if (!fields.length) throw Error('无法识别业务键。')
          const key = Object.fromEntries(fields.map((k) => [k, data[k]]))
          for (const k of fields) delete data[k]
          return { key, values: data }
        }
        const previous = new Map(
          rows(old, 'SELECT * FROM ' + table).map((r) => {
            const item = split(r)
            return [JSON.stringify(item.key), item]
          }),
        )
        for (const row of rows(next, 'SELECT * FROM ' + table)) {
          const { key, values } = split(row)
          const id = JSON.stringify(key),
            prior = previous.get(id)
          previous.delete(id)
          if (!prior) {
            if (kind === 'dev_farm') throw Error('请通过新增风场入口创建风场。')
            creates.push({ kind, action: 'create', key, values })
          } else {
            const delta = Object.fromEntries(
              Object.entries(values).filter(([k, v]) => prior.values[k] !== v),
            )
            if (Object.keys(delta).length)
              updates.push({ kind, action: 'update', key, values: delta })
          }
        }
        for (const { key } of previous.values()) deletes.push({ kind, action: 'delete', key })
      }
      return [...deletes.reverse(), ...creates, ...updates]
    }),
  )
}
export function applyProjectChanges(file: Snapshot, changes: ProjectChange[]) {
  return withDb(file, async (db) => {
    if (!Array.isArray(changes) || !changes.length) throw Error('变更列表为空。')
    db.run('PRAGMA foreign_keys=ON;BEGIN;PRAGMA defer_foreign_keys=ON')
    for (const [i, item] of changes.entries()) {
      try {
        const { kind, key, action, values } = item
        const { table, types, keys } = model(db, kind)
        const pk = keys(key)
        if (
          !pk.length ||
          pk.length !== Object.keys(key).length ||
          pk.some((k) => key[k] == null) ||
          (kind === 'inst_dependency' && pk.length !== 1)
        )
          throw Error('缺少完整业务键。')
        if (action === 'create' && kind === 'dev_farm') throw Error('新增风场请使用专用入口。')
        if (
          Object.keys(item).some((k) => !['kind', 'key', 'action', 'values'].includes(k)) ||
          !['create', 'update', 'delete'].includes(action) ||
          (action === 'delete'
            ? 'values' in item
            : !values || typeof values !== 'object' || Array.isArray(values))
        )
          throw Error('变更动作或字段无效。')
        const fields = Object.keys(values ?? {})
        if (fields.some((k) => pk.includes(k)) || (action === 'update' && !fields.length))
          throw Error('不可改写主键或空更新。')
        const bind = (name: string, v: Fields[string]): Value => {
          const t = types.get(name)
          if (!t) throw Error('未知字段 ' + name)
          if (v === null) return v
          if (t === 'BLOB' && typeof v === 'string') return encode({ name, type: t } as Column, v)
          if (
            t === 'TEXT'
              ? typeof v === 'string'
              : typeof v === 'number' &&
                Number.isFinite(v) &&
                (t !== 'INTEGER' || Number.isSafeInteger(v))
          )
            return v
          throw Error('字段类型无效 ' + name)
        }
        const ids = pk.map((k) => bind(k, key[k]))
        const args = fields.map((k) => bind(k, values![k]))
        const where = pk.map((k) => quote(k) + ' IS ?').join(' AND ')
        if (action === 'create') {
          const cols = [...pk, ...fields]
          db.run(
            'INSERT INTO ' +
              table +
              ' (' +
              cols.map(quote) +
              ') VALUES (' +
              cols.map(() => '?') +
              ')',
            [...ids, ...args],
          )
        } else {
          if (query(db, 'SELECT 1 FROM ' + table + ' WHERE ' + where, ids).length !== 1)
            throw Error('原记录不存在。')
          if (action === 'delete') db.run('DELETE FROM ' + table + ' WHERE ' + where, ids)
          else
            db.run(
              'UPDATE ' +
                table +
                ' SET ' +
                fields.map((k) => quote(k) + '=?').join(',') +
                ' WHERE ' +
                where,
              [...args, ...ids],
            )
        }
      } catch (e) {
        if (e instanceof Error)
          e.message = '第 ' + (i + 1) + ' 项 ' + (item?.kind ?? '') + '：' + e.message
        throw e
      }
    }
    basicIntegrity(db)
    validateResourceContracts(db)
    db.run('COMMIT')
    return snapshot(db, file.version)
  })
}
