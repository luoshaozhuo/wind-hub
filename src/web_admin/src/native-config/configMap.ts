import type { Table } from './catalog'

export type Entity = {
  id: string
  title: string
  detail: string
  tables: readonly Table[]
  x: number
  y: number
  needs?: readonly string[]
  builtin?: boolean
}
export const entities: readonly Entity[] = [
  {
    id: 'standards',
    title: '协议与数据类型',
    detail: '协议、原始类型、IEC 104 字典',
    tables: [
      'meta_protocol',
      'meta_datatype',
      'meta_protocol_datatype',
      'meta_iec104_type',
      'meta_iec104_cot',
    ],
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
    needs: ['units', 'standards'],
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
    needs: ['business', 'sets', 'standards', 'units'],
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
    needs: ['tables'],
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
    needs: ['models', 'groups'],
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
  const missing = (node.needs ?? []).filter((id) => {
    const prerequisite = entities.find((item) => item.id === id)!
    return !prerequisite.tables.every((table) => (totals[table] ?? 0) > 0)
  })
  return { count, missing, state: count > 0 ? 'ready' : missing.length ? 'blocked' : 'empty' }
}
