import type { DraftRow, DraftRows } from './configDraftSchema'
import { validateAddress } from './points'
import { MODBUS_REGISTER_TYPES, type PointAddress } from './types'

export type PointCatalog = {
  business: { id: string; label?: string; unit?: string; dtype?: string }[]
  units: { id: string; label?: string }[]
  datatypes: { id: string; label?: string }[]
  rawTypes: { protocol: string; id: string }[]
  iecTypes: { id: string; label?: string }[]
}
export const emptyPointCatalog = (): PointCatalog => ({
  business: [],
  units: [],
  datatypes: [],
  rawTypes: [],
  iecTypes: [],
})
const unique = (items: (string | undefined)[]) =>
  [...new Set(items.filter((id): id is string => !!id))].map((id) => ({ id }))

/** Backward compatibility for previews exported before the named dictionaries were embedded. */
export function observedPointCatalog(rows: DraftRows): PointCatalog {
  const protocols = new Map(rows.point_tables.map((row) => [row.id, row.protocol]))
  const rawTypes = [
    ...new Map(
      rows.points
        .filter((row) => row.data_type)
        .map((row) => {
          const protocol = protocols.get(row.table_id) ?? 'generic'
          return [protocol + ':' + row.data_type, { protocol, id: row.data_type! }] as const
        }),
    ).values(),
  ]
  const iecTypes = unique(
    rows.points
      .filter((row) => protocols.get(row.table_id) === 'iec104')
      .map((row) => readPointAddress(row.address).type),
  )
  return {
    business: unique(rows.points.map((row) => row.business)),
    units: unique(rows.points.map((row) => row.unit)),
    datatypes: unique(rows.points.map((row) => row.data_type)),
    rawTypes,
    iecTypes,
  }
}

export function dataTypesForProtocol(catalog: PointCatalog, protocol: string) {
  return protocol === 'generic'
    ? catalog.datatypes
    : catalog.rawTypes.filter((item) => item.protocol === protocol)
}

function parsePointAddress(value?: string): Record<string, unknown> {
  try {
    const parsed = JSON.parse(value || '{}')
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {}
  } catch {
    return {}
  }
}
export function readPointAddress(value?: string): Record<string, string> {
  return Object.fromEntries(
    Object.entries(parsePointAddress(value))
      .filter(([, v]) => typeof v === 'number' || typeof v === 'string')
      .map(([k, v]) => [k, String(v)]),
  )
}

export function validatePointEdit(
  row: DraftRow,
  old: DraftRow | undefined,
  protocol: string,
  catalog: PointCatalog,
  address: Record<string, string>,
) {
  if (
    !row.business ||
    (!catalog.business.some((p) => p.id === row.business) && old?.business !== row.business)
  )
    throw Error('请从配置库选择业务点。')
  if (
    !row.data_type ||
    (!dataTypesForProtocol(catalog, protocol).some((p) => p.id === row.data_type) &&
      old?.data_type !== row.data_type)
  )
    throw Error('请选择当前协议可用的数据类型。')
  if (protocol === 'modbus') {
    if (!row.unit?.trim()) throw Error('请选择单位。')
    if (!row.scale?.trim() || !Number.isFinite(Number(row.scale))) throw Error('请填写有效的比例。')
    if (!row.offset?.trim() || !Number.isFinite(Number(row.offset)))
      throw Error('请填写有效的偏移。')
    const register = address.address?.trim() ?? ''
    if (
      !MODBUS_REGISTER_TYPES.includes(address.type ?? '') ||
      !/^\d+$/.test(register) ||
      Number(register) > 65535
    )
      throw Error('请选择寄存器类型，地址应为 0 到 65535 的整数。')
  }
  if (row.unit && !catalog.units.some((p) => p.id === row.unit) && old?.unit !== row.unit)
    throw Error('请从配置库选择单位。')
  if (protocol === 'generic') return old?.address ?? ''
  if (old && JSON.stringify(address) === JSON.stringify(readPointAddress(old.address)))
    return old.address ?? ''
  const unsigned = (text: string | undefined, max: number) =>
    /^\d+$/.test(text ?? '') && Number(text) <= max ? Number(text) : undefined
  const cleaned: PointAddress = {}
  if (protocol === 'modbus') {
    cleaned.type = address.type
    cleaned.address = unsigned(address.address?.trim(), 65535)
    if (!MODBUS_REGISTER_TYPES.includes(address.type ?? '') || cleaned.address === undefined)
      throw Error('请选择寄存器类型，地址应为 0 到 65535 的整数。')
  } else if (protocol === 'ads') {
    if (address.symbol?.trim()) cleaned.symbol = address.symbol.trim()
    for (const id of ['index_group', 'index_offset'] as const) {
      const value = address[id]?.trim()
      if (value) {
        if (!/^(?:\d+|0x[0-9a-f]+)$/i.test(value) || Number(value) > 0xffffffff)
          throw Error('ADS 索引组和偏移需填写有效的十进制或十六进制整数。')
        cleaned[id] = value
      }
    }
    if (validateAddress(protocol, cleaned))
      throw Error('ADS 需填写符号名，或同时填写索引组和偏移。')
  } else if (protocol === 'iec104') {
    cleaned.ioa = unsigned(address.ioa, 0xffffff)
    cleaned.type = address.type
    if (cleaned.ioa === undefined || !catalog.iecTypes.some((item) => item.id === cleaned.type))
      throw Error('IEC104 需要有效的信息体地址及配置库中的类型标识。')
  } else throw Error('点表协议不支持。')
  const extra = parsePointAddress(old?.address)
  const editedKeys =
    protocol === 'ads'
      ? ['symbol', 'index_group', 'index_offset']
      : protocol === 'modbus'
        ? ['type', 'address']
        : ['ioa', 'type']
  for (const key of editedKeys) delete extra[key]
  return JSON.stringify({ ...extra, ...cleaned })
}
