import type { Database, Value as SqlValue } from 'sql.js'
import { emptyDraftRows, type DraftRows } from '../domain/configDraftSchema'
import { readSqlitePointCatalog } from './sqlitePointCatalog'

const releaseTables = [
  'dev_model',
  'inst_dev_ext_ads',
  'inst_dev_ext_iec104',
  'inst_dev_ext_modbus',
  'inst_sink',
  'inst_sink_ext_gateway',
  'inst_sink_ext_kafka',
  'inst_sink_ext_modbus',
  'inst_sink_ext_redis',
  'meta_datatype',
  'meta_iec104_cot',
  'meta_iec104_type',
  'meta_protocol',
  'meta_protocol_datatype',
  'meta_quantity',
  'meta_unit',
  'pt_business_point',
  'pt_group',
  'pt_member',
  'pt_point',
  'pt_point_ext_ads',
  'pt_point_ext_iec104',
  'pt_point_ext_modbus',
  'pt_point_group',
  'pt_set',
  'pt_table',
  'serv_collector',
  'serv_commander',
  'serv_configuration',
  'serv_data_generator',
  'serv_gateway',
  'serv_sink',
  'inst_broker',
  'dev_farm',
  'dev_group',
  'inst_device',
  'task_collector',
  'task_delivery',
  'task_gateway',
  'task_commander',
  'task_data_generator',
  'serv_storage',
  'serv_storage_farm',
  'meta_db_version',
  'meta_config_revision',
]
const quote = (name: string) => '"' + name.replace(/"/g, '""') + '"'
const read = (db: Database, sql: string): SqlValue[][] => {
  const rows = db.exec(sql + ' LIMIT 4501')[0]?.values ?? []
  if (rows.length > 4500) throw Error('原生配置表超过预览显示容量。')
  return rows
}
const show = (value: SqlValue | undefined): string => {
  if (value instanceof Uint8Array || String(value ?? '').length > 4096)
    throw Error('原生配置字段超出预览支持范围。')
  return String(value ?? '')
}
const nativeTasks = {
  gateway: {
    table: 'task_gateway',
    service: 'serv_gateway',
    key: 'gateway_id',
    detail: 't.device_id',
    binding:
      "CASE WHEN t.listen_host IS NOT NULL AND t.listen_port IS NOT NULL THEN t.listen_host || ':' || t.listen_port END",
  },
  commander: {
    table: 'task_commander',
    service: 'serv_commander',
    key: 'commander_id',
    detail: 't.device_id',
    binding: 't.control_points',
  },
  generator: {
    table: 'task_data_generator',
    service: 'serv_data_generator',
    key: 'generator_id',
    detail: 't.description',
    binding: 'NULL',
  },
} as const

export type NativeTaskKind = keyof typeof nativeTasks

export function readNativeTasks(db: Database, farm: string, kind: NativeTaskKind) {
  const { table, service, key, detail, binding } = nativeTasks[kind]
  const schema = regularTables(db)
  if (!schema.has(table) || !schema.has(service)) throw Error('当前配置库缺少任务数据表。')
  // 历史任务库可能只保存设备引用，预览时不构造控制点绑定。
  const sourceBinding =
    kind === 'commander' &&
    !db
      .exec('PRAGMA table_info(task_commander)')[0]
      ?.values.some((row) => row[1] === 'control_points')
      ? 'NULL'
      : binding
  const statement = db.prepare(
    `SELECT t.id, t.${key}, ${detail}, ${sourceBinding}, t.enabled
      FROM ${table} t JOIN ${service} s ON s.id = t.${key}
      WHERE s.farm_id = ? ORDER BY t.id LIMIT 4501`,
    [farm],
  )
  const rows: SqlValue[][] = []
  try {
    while (statement.step()) rows.push(statement.get())
  } finally {
    statement.free()
  }
  if (rows.length > 4500) throw Error('当前任务表超出预览容量。')
  return rows.map(([id, serviceId, detail, binding, enabled]) => ({
    id: show(id),
    service: show(serviceId),
    detail: show(detail),
    binding: show(binding),
    enabled: enabled === 1,
  }))
}

const normalizeSql = (sql: string) => sql.replace(/\s+/g, ' ').trim()

function regularTables(db: Database) {
  return new Map(
    (
      db.exec(
        "SELECT name, sql FROM sqlite_schema WHERE type='table' AND name NOT GLOB 'sqlite_*'",
      )[0]?.values ?? []
    ).flatMap(([name, sql]) =>
      typeof name === 'string' && typeof sql === 'string' && /^CREATE TABLE\b/i.test(sql)
        ? [[name, sql] as const]
        : [],
    ),
  )
}
export function validateSQLite(db: Database) {
  if (db.exec('PRAGMA quick_check(1)')[0]?.values[0]?.[0] !== 'ok')
    throw Error('SQLite 完整性检查失败，未替换当前 DB。')
  const statement = db.prepare('PRAGMA foreign_key_check')
  try {
    if (statement.step()) throw Error('SQLite 存在无效外键，未替换当前 DB。')
  } finally {
    statement.free()
  }
}
export function databaseCounts(db: Database) {
  const tableNames =
    db.exec("SELECT name FROM sqlite_schema WHERE type='table' AND name NOT GLOB 'sqlite_*'")[0]
      ?.values ?? []
  if (tableNames.length > 180) throw Error('配置库表数超过预览容量。')
  return {
    tables: tableNames.length,
    records: tableNames.reduce(
      (sum, [name]) =>
        sum +
        Number(db.exec('SELECT count(*) FROM ' + quote(String(name)))[0]?.values[0]?.[0] ?? 0),
      0,
    ),
  }
}
const groupKey = (farm: SqlValue | undefined, group: SqlValue | undefined) =>
  JSON.stringify([show(farm), show(group)])
const path = (host: SqlValue | undefined, ip: SqlValue | undefined, port: SqlValue | undefined) => {
  const address = show(ip) || show(host)
  return address && port != null
    ? (address.includes(':') ? '[' + address + ']' : address) + ':' + show(port)
    : address
}

function canInsertNativeFarm(db: Database) {
  return (
    normalizeSql(regularTables(db).get('dev_farm') ?? '') ===
      'CREATE TABLE "dev_farm"(id TEXT PRIMARY KEY NOT NULL CHECK(length(trim(id))>0), name TEXT NOT NULL CHECK(length(trim(name))>0), description TEXT, enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)))' &&
    !db.exec(
      "SELECT 1 FROM sqlite_schema WHERE type='trigger' AND lower(tbl_name)='dev_farm' LIMIT 1",
    )[0]?.values.length &&
    // Do not execute arbitrary index expressions/predicates during this insert.
    !db.exec(
      "SELECT 1 FROM sqlite_schema WHERE type='index' AND lower(tbl_name)='dev_farm' AND sql IS NOT NULL LIMIT 1",
    )[0]?.values.length
  )
}

export function insertNativeFarm(db: Database, farm: { id: string; name: string }) {
  if (!canInsertNativeFarm(db)) throw Error('此原生配置库不支持安全新增风场。')
  const duplicate = db.prepare('SELECT 1 FROM dev_farm WHERE lower(id) = lower(?)', [farm.id])
  try {
    if (duplicate.step()) throw Error('风场 ID 已存在。')
  } finally {
    duplicate.free()
  }
  db.run('PRAGMA query_only=OFF; PRAGMA foreign_keys=ON; BEGIN IMMEDIATE;')
  try {
    db.run('INSERT INTO dev_farm(id,name,enabled) VALUES (?,?,1)', [farm.id, farm.name])
    validateSQLite(db)
    db.run('COMMIT; PRAGMA query_only=ON;')
  } catch (error) {
    db.run('ROLLBACK; PRAGMA query_only=ON;')
    throw error
  }
}

export function readNativeFarmDatabase(db: Database) {
  const schema = regularTables(db)
  if (releaseTables.some((name) => !schema.has(name)))
    throw Error('不是完整的 WindHub 原生配置库（缺少必要表）；仅字典文件不支持导入。')
  const version = read(db, 'SELECT version FROM meta_db_version')
  if (version.length !== 1 || version[0]?.[0] !== '1.0.0')
    throw Error('当前预览不支持此 WindHub 原生配置库版本。')
  validateSQLite(db)
  const pointCatalog = readSqlitePointCatalog(db)
  if (!pointCatalog) throw Error('原生配置库缺少测点字典。')
  const farms = read(db, 'SELECT id, name FROM dev_farm WHERE enabled = 1 ORDER BY id').map(
    ([id, name]) => ({ id: show(id), name: show(name) || show(id) }),
  )
  const rows = emptyDraftRows()
  const scope = {
    device_groups: {} as Record<string, string>,
    instances: {} as Record<string, string>,
    collector_tasks: {} as Record<string, string>,
    delivery_tasks: {} as Record<string, string>,
  }
  rows.device_models = read(
    db,
    'SELECT id, name, device_type, point_table_name FROM dev_model ORDER BY id',
  ).map(([id, name, type, table]) => ({
    id: show(id),
    name: show(name),
    type_id: show(type),
    table_id: show(table),
  }))
  rows.device_types = [...new Set(rows.device_models.map(({ type_id }) => type_id!))]
    .sort()
    .map((id) => ({ id, name: id }))
  const groups = read(
    db,
    'SELECT farm_id, "group", description FROM dev_group ORDER BY farm_id, "group"',
  )
  const groupIds = new Map(
    groups.map(([farm, group]) => [
      groupKey(farm, group),
      groups.filter((row) => row[1] === group).length === 1
        ? show(group)
        : show(farm) + ' / ' + show(group),
    ]),
  )
  const groupId = (farm: SqlValue | undefined, group: SqlValue | undefined) =>
    groupIds.get(groupKey(farm, group)) ?? show(group)
  scope.device_groups = Object.fromEntries(
    groups.map(([farm, group]) => [groupId(farm, group), show(farm)]),
  )
  rows.device_groups = groups.map(([farm, group, label]) => ({
    id: groupId(farm, group),
    name: show(label) || show(group),
    type_id: '',
  }))
  rows.point_tables = read(db, 'SELECT name, protocol FROM pt_table ORDER BY name').map(
    ([id, protocol]) => ({ id: show(id), protocol: show(protocol), derived_from: '' }),
  )
  rows.point_groups = read(db, 'SELECT "group", description FROM pt_group ORDER BY "group"').map(
    ([id, description]) => ({ id: show(id), name: show(description) || show(id) }),
  )
  const devices = read(
    db,
    `SELECT d.id, d.model_id, d.farm_id, d."group", d.ip, d.port, d.enabled,
      m.device_type, m.point_table_name FROM ${schema.has('dev_group_member') ? 'inst_device_view' : 'inst_device'} AS d JOIN dev_model AS m ON m.id=d.model_id ORDER BY d.id`,
  )
  scope.instances = Object.fromEntries(devices.map(([id, , farm]) => [show(id), show(farm)]))
  rows.instances = devices.map(([id, model, farm, group, ip, port, enabled, type, table]) => ({
    id: show(id),
    model: show(model),
    group_id: groupId(farm, group),
    host: show(ip),
    port: show(port),
    enabled: show(enabled),
    type_id: show(type),
    table_id: show(table),
  }))
  const points = read(
    db,
    `SELECT member.table_name, point.name, point.set_id, point.protocol,
      point.business_point_name, point.raw_dtype, point.raw_unit, point.scale, point.offset,
      modbus.register_type, modbus.address, modbus.count, modbus.slave_id,
      ads.symbol, ads.index_group, ads.index_offset, iec.ca, iec.ioa, iec.type, iec.command_mode, iec.confirmation
    FROM pt_member AS member
    JOIN pt_point AS point ON point.name=member.point_name AND point.set_id=member.point_set_id
    LEFT JOIN pt_point_ext_modbus AS modbus ON modbus.point_name=point.name AND modbus.point_set_id=point.set_id
    LEFT JOIN pt_point_ext_ads AS ads ON ads.point_name=point.name AND ads.point_set_id=point.set_id
    LEFT JOIN pt_point_ext_iec104 AS iec ON iec.point_name=point.name AND iec.point_set_id=point.set_id
    ORDER BY member.table_name, point.name, point.set_id`,
  )
  const pointMultiplicity = new Map<string, number>()
  for (const [table, id] of points) {
    const key = JSON.stringify([table, id])
    pointMultiplicity.set(key, (pointMultiplicity.get(key) ?? 0) + 1)
  }
  rows.points = points.map(
    ([
      table,
      id,
      set,
      protocol,
      business,
      dtype,
      unit,
      scale,
      offset,
      registerType,
      address,
      count,
      slaveId,
      symbol,
      indexGroup,
      indexOffset,
      ca,
      ioa,
      iecType,
      commandMode,
      confirmation,
    ]) => {
      const mapping =
        protocol === 'modbus'
          ? { type: registerType, address, count, slave_id: slaveId }
          : protocol === 'ads'
            ? { symbol, index_group: indexGroup, index_offset: indexOffset }
            : protocol === 'iec104'
              ? { ca, ioa, type: iecType, command_mode: commandMode, confirmation }
              : {}
      return {
        table_id: show(table),
        id:
          (pointMultiplicity.get(JSON.stringify([table, id])) ?? 0) > 1
            ? show(id) + ' [' + show(set) + ']'
            : show(id),
        business: show(business),
        data_type: show(dtype),
        unit: show(unit),
        scale: show(scale),
        offset: show(offset),
        address: JSON.stringify(
          Object.fromEntries(Object.entries(mapping).filter(([, v]) => v != null)),
        ),
      }
    },
  )
  const collectors = read(
    db,
    `SELECT t.id, c.farm_id, t.device_group, t.point_group, t.interval_ms, t.enabled
    FROM task_collector AS t JOIN serv_collector AS c ON c.id=t.collector_id ORDER BY t.id`,
  )
  scope.collector_tasks = Object.fromEntries(collectors.map(([id, farm]) => [show(id), show(farm)]))
  rows.collector_tasks = collectors.map(([id, farm, group, pointGroup, interval, enabled]) => ({
    id: show(id),
    device_id: '',
    device_group: groupId(farm, group),
    point_group: show(pointGroup),
    interval: show(interval),
    enabled: show(enabled),
  }))
  const deliveries = read(
    db,
    `SELECT t.id, s.target_type, s.hostname, s.ip, s.port, t.enabled, svc.farm_id
    FROM task_delivery AS t JOIN inst_sink AS s ON s.id=t.sink_id JOIN serv_sink AS svc ON svc.id=t.sink_service_id ORDER BY t.id`,
  )
  scope.delivery_tasks = Object.fromEntries(
    deliveries.map(([id, , , , , , farm]) => [show(id), show(farm)]),
  )
  rows.delivery_tasks = deliveries.map(([id, kind, host, ip, port, enabled]) => ({
    id: show(id),
    kind: show(kind),
    target: path(host, ip, port),
    enabled: show(enabled),
  }))
  // The native schema uses route selectors, not a foreign key to a collector task ID; no synthetic associations.
  const nativePointGroupEdits =
    normalizeSql(schema.get('pt_group')!) ===
      'CREATE TABLE pt_group ("group" TEXT PRIMARY KEY NOT NULL, description TEXT)' &&
    !db.exec(
      "SELECT 1 FROM sqlite_schema WHERE type='trigger' AND lower(tbl_name)='pt_group' LIMIT 1",
    )[0]?.values.length &&
    [...schema.keys()].every(
      (name) =>
        !(db.exec('PRAGMA foreign_key_list(' + quote(name) + ')')[0]?.values ?? []).some(
          (fk) =>
            String(fk[2]).toLowerCase() === 'pt_group' &&
            [fk[5], fk[6]].some((action) => !['NO ACTION', 'RESTRICT'].includes(String(action))),
        ),
    )
  return {
    version: '1.0.0',
    rows,
    pointCatalog,
    nativePointGroupEdits,
    nativeFarmInserts: canInsertNativeFarm(db),
    farms,
    scope,
    ...databaseCounts(db),
  }
}

export function applyNativePointGroupEdit(db: Database, previous: DraftRows, next: DraftRows) {
  const editable = readNativeFarmDatabase(db).nativePointGroupEdits
  if (!editable) throw Error('此原生配置库不支持安全修改测点分组。')
  const before = new Map(previous.point_groups.map((row) => [row.id, row.name]))
  const after = new Map(next.point_groups.map((row) => [row.id, row.name]))
  if (next.point_groups.length !== after.size) throw Error('测点分组编号已存在。')
  db.run('PRAGMA query_only=OFF; PRAGMA foreign_keys=ON; BEGIN IMMEDIATE;')
  try {
    for (const [id, label] of after) {
      if (!before.has(id))
        db.run('INSERT INTO pt_group("group",description) VALUES (?,?)', [id!, label!])
      else if (before.get(id) !== label)
        db.run('UPDATE pt_group SET description=? WHERE "group"=?', [label!, id!])
    }
    for (const id of before.keys())
      if (!after.has(id)) db.run('DELETE FROM pt_group WHERE "group"=?', [id!])
    validateSQLite(db)
    db.run('COMMIT; PRAGMA query_only=ON;')
  } catch (error) {
    db.run('ROLLBACK; PRAGMA query_only=ON;')
    if (error instanceof Error && error.message.includes('FOREIGN KEY'))
      throw Object.assign(Error('该测点分组仍被引用，未删除。'), { cause: error })
    throw error
  }
}
