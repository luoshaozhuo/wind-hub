import type { Table } from './catalog'

export type Entity = {
  id: string
  title: string
  detail: string
  diagramDetail?: string
  tables: readonly Table[]
  x: number
  y: number
  needs?: Readonly<Record<string, readonly Table[]>>
  builtin?: boolean
}
export const entities: readonly Entity[] = [
  {
    id: 'standards',
    title: '数据类型与 IEC 104',
    detail: '内置类型、协议原始类型与 IEC 104 字典',
    diagramDetail: '原始类型与 IEC 104 字典',
    tables: ['meta_datatype', 'meta_protocol_datatype', 'meta_iec104_type', 'meta_iec104_cot'],
    x: 0,
    y: 8,
    builtin: true,
  },
  {
    id: 'units',
    title: '物理量与单位',
    detail: '工程单位及换算规则',
    tables: ['meta_quantity', 'meta_unit'],
    x: 0,
    y: 126,
  },
  {
    id: 'business',
    title: '业务点',
    detail: '定义有功、风速等数据含义',
    tables: ['pt_business_point'],
    x: 246,
    y: 126,
    needs: { units: ['meta_unit'], standards: ['meta_datatype'] },
  },
  {
    id: 'sets',
    title: '测点集',
    detail: '组织同一来源的原始测点',
    tables: ['pt_set'],
    x: 246,
    y: 244,
  },
  {
    id: 'points',
    title: '测点',
    detail: '业务点、协议地址与换算',
    tables: ['pt_point'],
    x: 492,
    y: 126,
    needs: {
      business: ['pt_business_point'],
      sets: ['pt_set'],
      standards: ['meta_protocol_datatype'],
      units: ['meta_unit'],
    },
  },
  {
    id: 'tables',
    title: '点表',
    detail: '选择协议及适用测点',
    tables: ['pt_table'],
    x: 738,
    y: 78,
  },
  {
    id: 'pointGroups',
    title: '测点分组',
    detail: '为任务选择一组测点',
    tables: ['pt_group'],
    x: 738,
    y: 214,
  },
  {
    id: 'models',
    title: '设备型号',
    detail: '风机、光伏、储能等型号',
    tables: ['dev_model'],
    x: 984,
    y: 78,
    needs: { tables: ['pt_table'] },
  },
  {
    id: 'groups',
    title: '设备分组',
    detail: '机型组及运维自定义组',
    tables: ['dev_group'],
    x: 984,
    y: 214,
  },
  {
    id: 'devices',
    title: '设备实例',
    detail: '选型号、分组及接入参数',
    tables: ['inst_device'],
    x: 1230,
    y: 146,
    needs: { models: ['dev_model'], groups: ['dev_group'] },
  },
  {
    id: 'brokers',
    title: '消息代理',
    detail: '采集与分发服务使用的代理',
    tables: ['inst_broker'],
    x: 0,
    y: 373,
  },
  {
    id: 'outputs',
    title: '输出目标',
    detail: 'Redis、Kafka、网关或 Modbus',
    tables: ['inst_sink'],
    x: 246,
    y: 373,
  },
]
export type Link = { from: string; to: string; kind?: 'optional' | 'automatic'; route?: number }
export const links: readonly Link[] = [
  { from: 'standards', to: 'business' },
  { from: 'units', to: 'business' },
  { from: 'business', to: 'points' },
  { from: 'units', to: 'points', route: 220 },
  { from: 'sets', to: 'points' },
  { from: 'standards', to: 'points', route: 15 },
  { from: 'points', to: 'tables', kind: 'optional' },
  { from: 'points', to: 'pointGroups', kind: 'optional' },
  { from: 'tables', to: 'models' },
  { from: 'models', to: 'groups', kind: 'automatic' },
  { from: 'models', to: 'devices' },
  { from: 'groups', to: 'devices' },
]
export const modelTypes: Record<string, string> = {
  turbine: '风力发电机',
  pv: '光伏',
  pcs: '储能',
  meter: '电表',
  server: '服务器',
  other: '其他',
}
export const modelGroupName = (model: string) => '机型 · ' + model

export const entityStatus = (node: Entity, totals: Record<string, number>) => {
  const count = node.tables.reduce((n, table) => n + (totals[table] ?? 0), 0)
  const missing = Object.entries(node.needs ?? {})
    .filter(([, tables]) => tables.some((table) => !totals[table]))
    .map(([id]) => id)
  return { count, missing, state: count > 0 ? 'ready' : missing.length ? 'blocked' : 'empty' }
}

export const badgeText = {
  ready: '已配置',
  builtin: '内置字典',
  empty: '未配置',
  blocked: '缺少上游',
  readonly: '只读',
  loading: '读取中',
} as const
export function entityBadge(
  node: Entity,
  status: ReturnType<typeof entityStatus>,
  options: {
    native: boolean
    loading: boolean
    builtInReference: boolean
    compatibleReadOnly: boolean
  },
): keyof typeof badgeText {
  if (options.loading) return 'loading'
  if (node.builtin && status.count) return 'builtin'
  if (status.count) return 'ready'
  if (options.builtInReference) return 'builtin'
  if (node.builtin || options.compatibleReadOnly) return 'readonly'
  return options.native && status.missing.length ? 'blocked' : 'empty'
}

/** Synthetic graph data only; never passed to the configuration editor or persistence. */
export const graphStateExample = {
  totals: {
    meta_datatype: 13,
    meta_protocol_datatype: 23,
    meta_iec104_type: 21,
    meta_quantity: 80,
    meta_unit: 269,
    pt_business_point: 12,
    pt_set: 2,
    dev_group: 1,
  },
  unavailable: {
    brokers: '本示例不开放此项。',
  } as Readonly<Record<string, string>>,
}
