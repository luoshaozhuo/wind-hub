import { rows, withDb, type Snapshot, type Input } from './database'
const conversions: Record<string, string> = {
  'watt:kilowatt': 'w_to_kw',
  'var:kilovar': 'var_to_kvar',
  'radian_per_second:revolution_per_minute': 'rad_s_to_rpm',
}
export type Route = {
  source_device_id: string
  source_point_id: string
  variable_id: string
  conversion?: string
}
export type Port = {
  device: string
  protocol: string
  point: string
  model: string
  unit: string
  symbol: string
  dtype: string
}
export type Catalog = { ports: Port[]; sources: Port[]; targets: Port[]; gateway: boolean }
export function decodeRoutes(text?: string | null): Route[] {
  const data: unknown = JSON.parse(text || '[]')
  if (!Array.isArray(data) || data.some((x) => !x || typeof x !== 'object' || Array.isArray(x)))
    throw new Error('映射应为对象数组')
  return data
}
export function resolveUnits(row: Route, catalog: Catalog) {
  const from = catalog.sources.find(
    (p) => p.device === row.source_device_id && p.point === row.source_point_id,
  )
  const to = catalog.targets.find((p) => p.point === row.variable_id)
  if (!from || !to) return { label: '请选择两端字段', conversion: null }
  const label = from.symbol + ' → ' + to.symbol
  if (
    from.dtype.startsWith('int') &&
    to.dtype === 'bool' &&
    from.unit === 'none' &&
    to.unit === 'none'
  )
    return { label: label + ' (0/1)', conversion: 'int01_to_bool' }
  if (from.dtype !== to.dtype && !(from.dtype.startsWith('float') && to.dtype.startsWith('float')))
    return { label: label + ' · 类型不匹配', conversion: null }
  const conversion = from.unit === to.unit ? '' : conversions[from.unit + ':' + to.unit]
  return conversion === undefined
    ? { label: label + ' · 不支持换算', conversion: null }
    : { label, conversion }
}
export function outputOptions(row: Route, catalog: Catalog, occupied: ReadonlySet<string>) {
  const choices = new Map<string, { symbol: string; points: Port[] }>()
  if (!row.source_device_id || !row.source_point_id) return choices
  for (const point of catalog.targets) {
    if (occupied.has(point.point)) continue
    const pair = resolveUnits({ ...row, variable_id: point.point }, catalog)
    if (pair.conversion === null) continue
    let option = choices.get(point.unit)
    if (!option) {
      option = { symbol: point.symbol, points: [] }
      choices.set(point.unit, option)
    }
    option.points.push(point)
  }
  return choices
}
export function validateRoutes(routes: Route[], catalog: Catalog) {
  const seen = new Set<string>()
  if (!routes.length) throw new Error('请添加网关输出字段')
  for (const row of routes) {
    if (
      !catalog.sources.some(
        (s) => s.device === row.source_device_id && s.point === row.source_point_id,
      )
    )
      throw new Error('源点不在采集任务内')
    if (!catalog.targets.some((t) => t.point === row.variable_id))
      throw new Error('输出变量不在网关点表内')
    if (seen.has(row.variable_id)) throw new Error('输出变量重复绑定')
    seen.add(row.variable_id)
  }
}
export function gatewayCatalog(file: Snapshot, farm: string, input: Input) {
  return withDb(file, (db) => {
    const base =
      'SELECT d.id device,d.protocol protocol,m.id model,p.point_name point,r.raw_unit,r.raw_dtype,b.unit,b.dtype,u.symbol raw_symbol,v.symbol business_symbol FROM inst_device d JOIN dev_model m ON m.id=d.model_id JOIN pt_table a ON a.name=m.point_table_name AND a.protocol=d.protocol JOIN pt_member p ON p.table_name=a.name JOIN pt_point r ON r.name=p.point_name AND r.set_id=p.point_set_id JOIN pt_business_point b ON b.name=r.business_point_name JOIN meta_unit u ON u.unit=r.raw_unit JOIN meta_unit v ON v.unit=b.unit '
    const where = ' WHERE d.farm_id=?'
    const read = (sql: string, args: string[], business = false) =>
      rows(db, base + sql, args).map((r) => ({
        device: String(r.device),
        protocol: String(r.protocol),
        point: String(r.point),
        model: String(r.model),
        unit: String(business ? r.unit : r.raw_unit),
        dtype: String(business ? r.dtype : r.raw_dtype),
        symbol: String((business ? r.business_symbol : r.raw_symbol) || '无量纲'),
      }))
    const sink = input.sink_id || ''
    const gateway =
      rows(db, 'SELECT sink_id FROM inst_sink_ext_gateway WHERE sink_id=?', [sink]).length > 0
    const ports = read(where, [farm])
    const occupied = new Set<string>()
    if (gateway)
      for (const task of rows(
        db,
        'SELECT target_mappings FROM task_delivery WHERE sink_id=? AND id<>? AND enabled=1 AND retired=0',
        [sink, input.id || ''],
      )) {
        for (const route of decodeRoutes(String(task.target_mappings)))
          occupied.add(route.variable_id)
      }
    const sources = gateway
      ? read(
          'JOIN dev_group_member b ON b.device_id=d.id AND b.farm_id=d.farm_id JOIN task_collector c ON c.device_group=b.device_group AND c.model_id=d.model_id JOIN pt_point_group pg ON pg.point_name=p.point_name AND pg.point_set_id=p.point_set_id AND pg."group"=c.point_group' +
            where +
            ' AND c.id=? AND c.retired=0 AND d.enabled=1',
          [farm, input.collector_task_id || ''],
          input.data_level === 'business',
        )
      : []
    const targets = gateway
      ? read(
          'JOIN task_gateway g ON g.device_id=d.id JOIN inst_sink_ext_gateway e ON e.gateway_id=g.id' +
            where +
            ' AND e.sink_id=?',
          [farm, sink],
        )
      : []
    return { ports, sources, targets: targets.filter((t) => !occupied.has(t.point)), gateway }
  })
}
