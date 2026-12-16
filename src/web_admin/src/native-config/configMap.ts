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
  externalCount?: 'deploymentServers'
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
    title: '单位',
    detail: '工程单位及换算规则，仅供查阅',
    diagramDetail: '工程单位及换算规则',
    tables: ['meta_unit'],
    x: 246,
    y: 126,
    builtin: true,
    needs: { quantities: ['meta_quantity'] },
  },
  {
    id: 'quantities',
    title: '物理量',
    detail: '发布内置的物理量及基准单位，仅供查阅',
    diagramDetail: '物理量及基准单位',
    tables: ['meta_quantity'],
    x: 0,
    y: 126,
    builtin: true,
  },
  {
    id: 'business',
    title: '业务点',
    detail: '定义有功、风速等数据含义',
    tables: ['pt_business_point'],
    x: 246,
    y: 8,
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
      pointGroups: ['pt_group'],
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
    needs: { points: ['pt_point'] },
  },
  {
    id: 'pointGroups',
    title: '测点分组',
    detail: '先定义分组，再由测点选择归属',
    diagramDetail: '先定义分组供测点归集',
    tables: ['pt_group'],
    x: 246,
    y: 362,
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
    id: 'outputs',
    title: 'Sink 实例',
    detail: '与任务配置的输出目标共用。可配置 Redis、Kafka、网关或 Modbus。',
    diagramDetail: '供分发任务选用的输出目标',
    tables: ['inst_sink'],
    x: 1230,
    y: 272,
  },
  {
    id: 'brokers',
    title: 'Broker 实例',
    detail: '登记消息代理，供服务和任务引用。',
    diagramDetail: '消息代理与接入参数',
    tables: ['inst_broker'],
    x: 1230,
    y: 20,
  },
  {
    id: 'servers',
    title: '服务器实例',
    detail: '登记当前风场的部署服务器，与系统监控共用。',
    diagramDetail: '系统监控共用的部署主机',
    tables: [],
    externalCount: 'deploymentServers',
    x: 1230,
    y: 398,
  },
]
export type Link = { from: string; to: string; route?: number }
export const links: readonly Link[] = [
  { from: 'standards', to: 'business' },
  { from: 'units', to: 'business' },
  { from: 'quantities', to: 'units' },
  { from: 'business', to: 'points' },
  { from: 'units', to: 'points' },
  { from: 'sets', to: 'points' },
  { from: 'standards', to: 'points', route: -24 },
  { from: 'points', to: 'tables' },
  { from: 'pointGroups', to: 'points' },
  { from: 'tables', to: 'models' },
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

const entityById = new Map(entities.map((node) => [node.id, node]))

type EntityStatus = { count: number; missing: string[]; state: 'blocked' | 'ready' | 'empty' }

export function entityStatus(node: Entity, totals: Record<string, number>): EntityStatus {
  const count = node.externalCount
    ? (totals[node.externalCount] ?? 0)
    : node.tables.reduce((n, table) => n + (totals[table] ?? 0), 0)
  const missing = Object.entries(node.needs ?? {})
    .filter(([id, tables]) => {
      if (tables.some((table) => !totals[table])) return true
      const upstream = entityById.get(id)
      return !!upstream && entityStatus(upstream, totals).missing.length > 0
    })
    .map(([id]) => id)
  const state: 'blocked' | 'ready' | 'empty' = missing.length
    ? 'blocked'
    : count
      ? 'ready'
      : 'empty'
  return { count, missing, state }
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
  if (options.native && status.state === 'blocked') return 'blocked'
  if (node.builtin && status.count) return 'builtin'
  if (status.count) return 'ready'
  if (options.builtInReference) return 'builtin'
  if (node.builtin || options.compatibleReadOnly) return 'readonly'
  return 'empty'
}
