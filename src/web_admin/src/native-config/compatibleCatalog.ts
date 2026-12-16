import type { DraftRows } from '../domain/configDraftSchema'
import { legacyPointCatalog, type PointCatalog } from '../domain/pointCatalog'

type ViewRow = { name: string; detail?: string; unit?: string; dtype?: string }
export type CatalogView = { key: string; title: string; rows: ViewRow[]; reference?: true }
export type CompatibilityCatalog = ReturnType<typeof compatibleCatalog>

export function compatibleCatalog(rows: DraftRows, saved?: PointCatalog) {
  const catalog = saved ?? legacyPointCatalog(rows)
  const protocols = [
    ...new Set([
      ...rows.point_tables.map((r) => r.protocol).filter(Boolean),
      ...catalog.rawTypes.map((r) => r.protocol),
    ]),
  ]
  const describe = (entries: { id: string; label?: string; unit?: string; dtype?: string }[]) =>
    entries.map(({ id, label, unit, dtype }) => ({ name: id, detail: label, unit, dtype }))
  const byEntity: Record<string, CatalogView[]> = {
    standards: [
      { key: 'meta_protocol', title: '通信协议', rows: protocols.map((name) => ({ name })) },
      { key: 'meta_datatype', title: '数据类型', rows: describe(catalog.datatypes) },
      {
        key: 'meta_protocol_datatype',
        title: '协议原始类型',
        rows: catalog.rawTypes.map((r) => ({ name: r.id, detail: r.protocol })),
      },
      { key: 'meta_iec104_type', title: 'IEC 104 类型', rows: describe(catalog.iecTypes) },
    ],
    units: [{ key: 'meta_unit', title: '单位', rows: describe(catalog.units) }],
    business: [{ key: 'pt_business_point', title: '业务点', rows: describe(catalog.business) }],
    brokers: [{ key: 'inst_broker', title: '消息代理', rows: [] }],
    outputs: [
      {
        key: 'inst_sink',
        title: '输出目标',
        rows: rows.delivery_tasks
          .filter((r) => r.target || r.kind)
          .map((r) => ({
            name: r.id ?? '',
            detail: [r.kind, r.target].filter(Boolean).join(' · '),
          })),
      },
    ],
  }
  const counts = Object.fromEntries(
    Object.values(byEntity).flatMap((views) => views.map((view) => [view.key, view.rows.length])),
  )
  return { byEntity, counts }
}

/** Offer a reference without counting it or writing it into the working configuration. */
export function withIec104Reference(views: CatalogView[], reference: CatalogView[]) {
  return [
    ...views.filter(
      (view) => view.key !== 'meta_iec104_type' || view.rows.length || !reference.length,
    ),
    ...reference.filter(
      (view) =>
        view.key !== 'meta_iec104_type' || !views.some((v) => v.key === view.key && v.rows.length),
    ),
  ]
}
