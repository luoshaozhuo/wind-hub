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
  if (!source) throw Error('来源点表不存在。')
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
