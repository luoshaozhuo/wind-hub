import type { Database } from 'sql.js'
import type { PointCatalog } from '../domain/pointCatalog'

const maxRows = 4500

/** Read only the catalog contract from regular enumerated tables, never config or DDL. */
export function readSqlitePointCatalog(db: Database): PointCatalog | undefined {
  db.run('PRAGMA trusted_schema=OFF; PRAGMA query_only=ON;')
  const schema = db.exec('SELECT name, type, sql FROM sqlite_schema')[0]?.values ?? []
  const required = [
    'pt_business_point',
    'meta_unit',
    'meta_datatype',
    'meta_protocol_datatype',
    'meta_iec104_type',
  ]
  if (!schema.some(([name]) => name === required[0])) return
  if (
    required.some(
      (name) =>
        !schema.some(
          ([n, type, sql]) =>
            n === name && type === 'table' && /^CREATE TABLE\b/i.test(String(sql)),
        ),
    )
  )
    throw Error('配置库缺少支持的测点字典表。')
  const query = (sql: string) => {
    const rows = db.exec(sql + ' LIMIT ' + (maxRows + 1))[0]?.values ?? []
    if (rows.length > maxRows) throw Error('测点字典超过预览容量。')
    return rows.map((row) =>
      row.map((v) => {
        const text = String(v ?? '')
        if (text.length > 500) throw Error('测点字典字段超过预览长度限制。')
        return text
      }),
    )
  }
  return {
    business: query(
      'SELECT name, description, unit, dtype FROM pt_business_point ORDER BY name',
    ).map(([id, label, unit, dtype]) => ({ id: id!, label, unit, dtype })),
    units: query('SELECT unit, symbol FROM meta_unit ORDER BY unit').map(([id, label]) => ({
      id: id!,
      label,
    })),
    datatypes: query('SELECT dtype, description FROM meta_datatype ORDER BY dtype').map(
      ([id, label]) => ({ id: id!, label }),
    ),
    rawTypes: query(
      'SELECT protocol, raw_dtype FROM meta_protocol_datatype ORDER BY protocol, raw_dtype',
    ).map(([protocol, id]) => ({ id: id!, protocol: protocol! })),
    iecTypes: query('SELECT name, description FROM meta_iec104_type ORDER BY name').map(
      ([id, label]) => ({ id: id!, label }),
    ),
  }
}

export function decodePointCatalog(value: string): PointCatalog {
  const parsed = JSON.parse(value)
  for (const key of ['business', 'units', 'datatypes', 'rawTypes', 'iecTypes']) {
    if (
      !Array.isArray(parsed?.[key]) ||
      parsed[key].length > maxRows ||
      parsed[key].some(
        (row: Record<string, unknown> | null) =>
          !row ||
          typeof row.id !== 'string' ||
          !row.id ||
          Object.values(row).some((v) => typeof v !== 'string' || v.length > 500),
      )
    )
      throw Error('预览文件中的测点字典格式无效。')
  }
  return parsed
}
