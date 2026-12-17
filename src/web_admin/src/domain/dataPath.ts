export const dataPathCategories = [
  ['association', '关联'],
  ['source', 'Source（设备、测点）'],
  ['sink', 'Sink'],
  ['delivery', 'Delivery'],
  ['gateway', 'Gateway'],
  ['broker', '中间件'],
] as const
export type DataPathCategory = (typeof dataPathCategories)[number][0]

type Field = {
  key: string
  label: string
  kind: 'text' | 'port' | 'positive' | 'number' | 'boolean' | 'ref'
  target?: string
}
const field = (
  key: string,
  label: string,
  kind: Field['kind'] = 'text',
  target?: string,
): Field => ({ key, label, kind, target })

// Source columns correspond to the deployment SQLite schema; keys remain immutable.
export const resourceFields: Record<string, Field[]> = {
  task_collector: [
    field('interval_ms', '采样间隔（ms）', 'positive'),
    field('enabled', '启用', 'boolean'),
  ],
  pt_member: [],
  inst_device: [
    field('name', '名称'),
    field('ip', 'IP 地址'),
    field('port', '端口', 'port'),
    field('enabled', '启用', 'boolean'),
  ],
  pt_point: [
    field('scale', '比例系数', 'number'),
    field('offset', '偏移量', 'number'),
    field('description', '说明'),
  ],
  inst_sink: [
    field('hostname', '主机名'),
    field('port', '端口', 'port'),
    field('enabled', '启用', 'boolean'),
  ],
  task_delivery: [
    field('sink_id', '投递目标', 'ref', 'inst_sink'),
    field('period_ms', '周期（ms）', 'positive'),
    field('enabled', '启用', 'boolean'),
  ],
  task_gateway: [
    field('device_id', '关联设备', 'ref', 'inst_device'),
    field('listen_port', '监听端口', 'port'),
    field('enabled', '启用', 'boolean'),
  ],
  inst_broker: [
    field('hostname', '主机名'),
    field('port', '端口', 'port'),
    field('enabled', '启用', 'boolean'),
  ],
}

export type DataPathValue = string | number | boolean
export type DataPathRecord = {
  id: string
  title: string
  table: string
  category: DataPathCategory
  key: string
  summary: string
  fields: Record<string, DataPathValue>
}
export type DataPathSnapshot = { hash: string; records: DataPathRecord[] }
export type DataPathPatch = { id: string; fields: Record<string, DataPathValue> }

export function dataPathChanges(base: DataPathRecord[], draft: DataPathRecord[]): DataPathPatch[] {
  return base.flatMap((record) => {
    const next = draft.find((entry) => entry.id === record.id)
    const fields = Object.fromEntries(
      Object.entries(next?.fields ?? {}).filter(
        ([key, value]) => !Object.is(record.fields[key], value),
      ),
    )
    return Object.keys(fields).length ? [{ id: record.id, fields }] : []
  })
}

export function applyDataPathChanges(records: DataPathRecord[], patches: DataPathPatch[]) {
  if (!Array.isArray(patches) || patches.length < 1 || patches.length > 128)
    throw new Error('一次 Apply 须包含 1 至 128 条资源变更。')
  const seen = new Set<string>()
  const draft = records.map((record) => ({ ...record, fields: { ...record.fields } }))
  for (const patch of patches) {
    const record = draft.find(({ id }) => id === patch?.id)
    if (
      !record ||
      seen.has(record.id) ||
      !patch.fields ||
      typeof patch.fields !== 'object' ||
      Array.isArray(patch.fields) ||
      !Object.keys(patch.fields).length
    )
      throw new Error('存在未知、重复或空白的资源变更。')
    seen.add(record.id)
    for (const [key, value] of Object.entries(patch.fields)) {
      const spec = resourceFields[record.table]?.find((entry) => entry.key === key)
      const valid =
        spec &&
        (spec.kind === 'boolean'
          ? typeof value === 'boolean'
          : spec.kind === 'ref'
            ? records.some((row) => row.table === spec.target && row.key === value)
            : spec.kind === 'text'
              ? typeof value === 'string' && Boolean(value.trim()) && value.length <= 256
              : typeof value === 'number' &&
                Number.isFinite(value) &&
                (spec.kind === 'number' ||
                  (Number.isSafeInteger(value) &&
                    value > 0 &&
                    (spec.kind !== 'port' || value <= 65535))))
      if (!valid || (key === 'ip' && (typeof value !== 'string' || !validIPv4(value))))
        throw new Error(`${record.title}：${spec?.label ?? key}无效或关联不存在。`)
      record.fields[key] = value
    }
  }
  return draft
}

function validIPv4(value: string) {
  const octets = value.split('.')
  return (
    octets.length === 4 && octets.every((part) => /^\d{1,3}$/.test(part) && Number(part) <= 255)
  )
}
