import type { DraftRows } from '../domain/configDraftSchema'
import { legacyPointCatalog, type PointCatalog } from '../domain/pointCatalog'
import { configTables, graphDictionaryFields, type GraphDictionaryTable } from './catalog'
import type { GraphDictionaryData, Row } from './database'

export type CatalogView = {
  key: string
  title: string
  fields: readonly string[]
  rows: Row[]
  source: 'current' | 'release' | 'observed' | 'unavailable'
}

const standards = [
  'meta_datatype',
  'meta_protocol_datatype',
  'meta_iec104_type',
  'meta_iec104_cot',
] as const
const units = ['meta_quantity', 'meta_unit'] as const

export function compatibleCatalog(
  rows: DraftRows,
  saved?: PointCatalog,
  current: GraphDictionaryData = {},
  release: GraphDictionaryData = {},
) {
  const catalog = saved ?? legacyPointCatalog(rows)
  const view = (
    key: GraphDictionaryTable,
    data = current[key],
    source: CatalogView['source'] = data === undefined ? 'unavailable' : 'current',
  ): CatalogView => ({
    key,
    title: configTables[key],
    fields: graphDictionaryFields[key],
    rows: data ?? [],
    source,
  })
  const dictionary = (key: GraphDictionaryTable) =>
    current[key] !== undefined
      ? view(key)
      : release[key] !== undefined
        ? view(key, release[key], 'release')
        : view(key)
  const usedIec =
    current.meta_iec104_type === undefined && catalog.iecTypes.length
      ? [
          {
            ...view(
              'meta_iec104_type',
              catalog.iecTypes.map(({ id, label }) => ({
                name: id,
                description: label ?? null,
              })),
              'observed',
            ),
            key: 'used_iec104_type',
            title: '当前测点已用类型',
            fields: ['name', 'description'],
          } satisfies CatalogView,
        ]
      : []
  const observedBusiness = catalog.business.map(({ id, label, unit, dtype }) => ({
    name: id,
    description: label ?? null,
    unit: unit ?? null,
    dtype: dtype ?? null,
  }))
  const outputView =
    current.inst_sink === undefined && rows.delivery_tasks.length
      ? {
          ...view(
            'inst_sink',
            rows.delivery_tasks.map((r) => ({
              id: r.id ?? '',
              target_type: r.kind ?? '',
              target: r.target ?? '',
            })),
            'observed',
          ),
          title: '分发任务引用的目标',
          fields: ['id', 'target_type', 'target'],
        }
      : view('inst_sink')
  const byEntity: Record<string, CatalogView[]> = {
    standards: [...standards.map(dictionary), ...usedIec],
    units: units.map(dictionary),
    business: [
      current.pt_business_point === undefined
        ? view('pt_business_point', observedBusiness, saved ? 'current' : 'observed')
        : view('pt_business_point'),
    ],
    brokers: [view('inst_broker')],
    outputs: [outputView],
  }
  const counts = Object.fromEntries(
    Object.values(byEntity).flatMap((views) =>
      views.filter((v) => v.source === 'current').map((v) => [v.key, v.rows.length]),
    ),
  )
  return { byEntity, counts }
}
