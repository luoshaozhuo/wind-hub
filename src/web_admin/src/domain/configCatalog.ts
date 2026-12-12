import type { DraftRow, DraftRows } from './configDraftSchema'

export const serverType = 'deployment-server'
export const serverModel = 'deployment-server'

export function modelsForType(rows: DraftRows, type: string) {
  return rows.device_models.filter((model) => model.type_id === type)
}

/** A derived table starts as a snapshot and can be edited independently. */
export function derivePointTable(rows: DraftRows, row: DraftRow): DraftRows {
  const id = row.id?.trim()
  const source = rows.point_tables.find((table) => table.id === row.derived_from)
  if (!id || rows.point_tables.some((table) => table.id === id))
    throw Error('点表编号不能为空或重复。')
  if (!source || !canUseSource(rows, id, source.id!)) throw Error('源表不存在或产生循环。')
  return {
    ...rows,
    point_tables: [...rows.point_tables, { ...row, id, protocol: source.protocol ?? 'generic' }],
    points: [
      ...rows.points,
      ...rows.points
        .filter((point) => point.table_id === source.id)
        .map((point) => ({ ...point, table_id: id })),
    ],
  }
}

export function canUseSource(rows: DraftRows, target: string, source: string) {
  const visited = new Set([target])
  let current = source
  while (current) {
    if (visited.has(current)) return false
    visited.add(current)
    const row = rows.point_tables.find((item) => item.id === current)
    if (!row) return false
    current = row.derived_from || ''
  }
  return true
}

export function editPointTable(rows: DraftRows, row: DraftRow, old: DraftRow): DraftRows {
  const source = rows.point_tables.find((item) => item.id === row.derived_from)
  const changed = (row.derived_from || '') !== (old.derived_from || '')
  const own = rows.points.filter((point) => point.table_id === old.id)
  if (changed && row.derived_from && (!source || !canUseSource(rows, old.id!, row.derived_from)))
    throw Error('源表不存在、指向自身或产生循环。')
  if (own.length && row.protocol !== old.protocol)
    throw Error('点表已有测点，不能直接更改协议，以免地址格式失效。')
  if (changed && source && source.protocol !== row.protocol)
    throw Error('源表与当前点表必须使用相同协议。')
  const known = new Set(own.map((point) => point.id))
  const add =
    changed && source
      ? rows.points
          .filter((point) => point.table_id === source.id && !known.has(point.id))
          .map((point) => ({ ...point, table_id: old.id! }))
      : []
  return {
    ...rows,
    point_tables: rows.point_tables.map((item) => (item.id === old.id ? row : item)),
    points: [...rows.points, ...add],
  }
}
