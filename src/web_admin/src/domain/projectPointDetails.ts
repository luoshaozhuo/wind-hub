type WirePoint = Record<string, unknown>
type RawTables = Record<string, WirePoint>

function record(input: unknown): WirePoint {
  return input && typeof input === 'object' && !Array.isArray(input) ? (input as WirePoint) : {}
}
export function stringValue(input: unknown): string {
  return typeof input === 'string' ? input.trim() : ''
}

export function rawPointDetails(tables: RawTables, tableId: string, pointId: string) {
  const seen = new Set<string>()
  let id = tableId
  while (id && !seen.has(id)) {
    seen.add(id)
    const table = tables[id]
    if (!table) break
    const match = record(table.points)[pointId]
    if (match) return record(match)
    if (Array.isArray(table.remove_points) && table.remove_points.includes(pointId)) break
    id = stringValue(table.parent_id)
  }
  return {}
}

export function protocolAccess(protocol: string, wireAddress: unknown) {
  const address = record(wireAddress)
  if (protocol === 'ads')
    return {
      label: '只读',
      description: '当前 wind-hub 配置规则，不代表 PLC 符号权限',
      tone: 'info',
    } as const
  const kind = stringValue(
    protocol === 'modbus'
      ? (address.register_type ?? address.type)
      : (address.type_id ?? address.type),
  )
  if (protocol === 'modbus') {
    if (kind === 'input' || kind === 'discrete_input')
      return { label: '只读', description: kind, tone: 'info' } as const
    if (kind === 'holding' || kind === 'coil')
      return { label: '读写', description: kind, tone: 'success' } as const
  }
  if (protocol === 'iec104') {
    if (kind.startsWith('M_'))
      return { label: '监测（读）', description: kind, tone: 'info' } as const
    if (kind.startsWith('C_'))
      return { label: '控制（写）', description: kind, tone: 'warning' } as const
  }
  return {
    label: '未确认',
    description: kind || '配置未提供可识别的协议地址',
    tone: 'info',
  } as const
}
