export type DraftRow = Record<string, string>
type Field = {
  id: string
  label: string
  required?: boolean
  options?: readonly string[]
  ref?: DraftTable
  integer?: boolean
}
type Table = { label: string; fields: Field[]; key: string[] }
const id = (label: string): Field => ({ id: 'id', label, required: true })
const field = (id: string, label: string, required = false): Field => ({ id, label, required })
const ref = (id: string, label: string, table: DraftTable, required = false): Field => ({
  id,
  label,
  ref: table,
  required,
})
const enabled: Field = {
  id: 'enabled',
  label: '启用',
  required: true,
  options: ['1', '0'],
  integer: true,
}
export type DraftTable =
  | 'device_types'
  | 'device_models'
  | 'device_groups'
  | 'point_tables'
  | 'point_groups'
  | 'points'
  | 'instances'
  | 'delivery_tasks'
  | 'collector_tasks'
  | 'collector_routes'
export const draftSchema: Record<DraftTable, Table> = {
  device_types: {
    label: '设备类型',
    key: ['id'],
    fields: [id('类型编号'), field('name', '类型名称', true)],
  },
  point_tables: {
    label: '点表',
    key: ['id'],
    fields: [
      id('点表编号'),
      field('derived_from', '来源点表'),
      {
        id: 'protocol',
        label: '协议',
        required: true,
        options: ['generic', 'modbus', 'ads', 'iec104'],
      },
    ],
  },
  point_groups: {
    label: '测点分组',
    key: ['id'],
    fields: [id('分组编号'), field('name', '分组名称', true)],
  },
  device_models: {
    label: '设备型号',
    key: ['id'],
    fields: [
      id('型号编号'),
      field('name', '型号名称', true),
      ref('type_id', '设备类型', 'device_types', true),
      ref('table_id', '默认点表', 'point_tables'),
    ],
  },
  device_groups: {
    label: '设备分组',
    key: ['id'],
    fields: [
      id('分组编号'),
      field('name', '分组名称', true),
      ref('type_id', '设备类型', 'device_types'),
    ],
  },
  points: {
    label: '测点',
    key: ['table_id', 'id'],
    fields: [
      ref('table_id', '点表', 'point_tables', true),
      id('测点编号'),
      field('business', '业务点'),
      field('data_type', '数据类型', true),
      field('unit', '单位'),
      field('address', '协议地址'),
      field('scale', '比例'),
      field('offset', '偏移'),
    ],
  },
  instances: {
    label: '设备实例',
    key: ['id'],
    fields: [
      id('设备编号'),
      ref('type_id', '设备类型', 'device_types', true),
      ref('model', '设备型号', 'device_models', true),
      ref('group_id', '设备分组', 'device_groups'),
      ref('table_id', '点表', 'point_tables'),
      field('host', 'IP / 主机名'),
      field('port', '端口'),
      enabled,
    ],
  },
  delivery_tasks: {
    label: '分发任务',
    key: ['id'],
    fields: [id('任务编号'), field('kind', '输出类型', true), field('target', '目标地址'), enabled],
  },
  collector_tasks: {
    label: '采集任务',
    key: ['id'],
    fields: [
      id('任务编号'),
      ref('device_id', '设备实例', 'instances'),
      ref('device_group', '设备分组', 'device_groups'),
      ref('point_group', '测点分组', 'point_groups'),
      field('interval', '采集周期'),
      enabled,
    ],
  },
  collector_routes: {
    label: '采集与分发关联',
    key: ['task_id', 'delivery_id'],
    fields: [
      ref('task_id', '采集任务', 'collector_tasks', true),
      ref('delivery_id', '分发任务', 'delivery_tasks', true),
    ],
  },
}
export const draftTables = Object.keys(draftSchema) as DraftTable[]
export type DraftRows = Record<DraftTable, DraftRow[]>
export const emptyDraftRows = () =>
  Object.fromEntries(draftTables.map((name) => [name, []])) as unknown as DraftRows
